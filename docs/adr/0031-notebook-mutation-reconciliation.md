# ADR-0031: Notebook pin mutations reconcile by intent, not by overwrite

- **Status:** accepted (owner, 23 November 2026, as the record of the code that ships; was: proposed)
- **Date:** 2026-10-30
- **Deciders:** DK
- **Related:** TASK-DK0071, ADR-0030 (persisted set-aside marks)

## Context

The notebook pins a highlight to a note with an idempotent `PUT`/`DELETE`
(`keepMark` / `unkeepMark`) and then re-reads the note's kept material
(`loadKept`). The read is cached per note and deduplicated per key
(`readingCache.once`), so a second read joins the first request instead of
starting another.

Pinning that way produced a reproducible glitch: **pin a comment, then unpin it
shortly after, and the row comes back.**

The interleaving:

1. Reader clicks pin. The intent is painted locally.
2. The `PUT` resolves. A kept read starts — call it read **A** — whose server
   snapshot still contains the pin.
3. Reader clicks unpin while read A is in flight. The `DELETE` resolves and
   refreshes. Because `once` deduplicates by key, this refresh **joins read A**
   rather than issuing a new request.
4. Read A lands. It is a snapshot of the state *before* the unpin. The panel
   treats any arriving read as authoritative, replaces its optimistic layer with
   it, and the pin reappears.
5. Nothing refreshes again, so the stale pin survives until the note is
   reopened. The server has no such pin.

Two independent defects, both structural:

- **No read fencing.** A read issued before a mutation can be applied after it.
  The page's revision counter guards a *component effect run*, not a *fetch*, and
  `once` keyed only by resource name happily merges pre- and post-mutation reads.
- **A read outranks the reader.** The only local state was a single overlay that
  *any* arriving read cleared. So the model answered "what did the server say
  last?" instead of "what did the reader ask for, and has the server caught up?".
  The `busy` map made it worse by silently dropping a click that arrived while a
  request was in flight, so the reader's second click did nothing at all.

This is the exact class of bug that live editors are built to avoid, so it is
worth naming how they avoid it before choosing our scale.

### How live editors do it

**Google Docs (operational transform, single authoritative server).** One server
owns the document and assigns each operation a revision. A client keeps the
operations it has sent but not seen acknowledged; it renders *server state with
its pending operations applied on top*. Incoming operations are transformed
against the pending ones and the pending ones are rebased, not discarded. A
response carrying a revision at or behind the client's state is dropped. Retries
are idempotent because operations carry identity, and unacknowledged operations
are re-sent after a reconnect. The essential property is not the transform
algorithm — it is that **unacknowledged local work is a layer the client owns**
and a server message can never silently undo it.

**Yjs / Automerge (CRDT).** Convergent merge instead of a total order: no
authority to wait for, so no "pending vs applied" distinction at all. This is the
right answer to *concurrent text edits by different people*, and the wrong answer
here — it buys merge semantics we do not need at the cost of a document format
and a dependency.

**Client-cache optimistic mutations (TanStack Query, Apollo, Relay, Linear,
Figma-like apps).** A mutation is applied to a local normalized cache
immediately, tagged by entity. Two details matter and are routinely missed:
`cancelQueries` on the affected key *before* the optimistic write, so an
already-in-flight refetch cannot clobber it; and rollback scoped to *that*
mutation rather than a full refetch of everything. Resolution replaces only the
affected entity fields.

**The shared shape.** The server list is a *base*, local unconfirmed work is a
*layer above it*, reads are *fenced* so an older snapshot cannot win, and
rollback is *per intent*. Everything expensive about OT exists to order
concurrent edits of the same text. We have none of that: our mutations are
idempotent end-state writes on one note by one reader.

## Decision

We will reconcile notebook pin mutations with **fenced reads plus per-mark
intents**, and not with operational transform or a CRDT.

1. **Reads are fenced by a monotonic mutation revision.**
   `once(key, cache, fetcher, fence)` keys the in-flight request by
   `(key, fence)` and refuses to write the cache from a fence older than the
   newest issued. A read issued before a pin can therefore neither join nor
   overwrite a read issued after it. `fence` defaults to `0`, so existing
   unfenced callers keep their behaviour.

2. **An intent is the reader's last word; a read is only a base.**
   `pendingMarks` holds, per highlight id, a desired end state (`pin` |
   `unpin`). The visible pinned list is `pinnedWithPending(serverIds, pending)`.
   An intent is cleared **only** by `settlePending`, which drops it when the
   server list already agrees with it. A read that has not caught up cannot
   clear it. This inverts the old model: the panel no longer answers "what did
   the server say last?".

3. **Intents coalesce and are sent one at a time per mark.**
   Repeated clicks collapse to one intent, so three clicks produce at most two
   requests and settle on the last one. In-flight state never blocks input: the
   button stays clickable, shows `aria-busy`, and the next intent is sent when
   the current request returns. A server refusal drops that intent, says so, and
   leaves the reader looking at the truth.

Consequences of the split: no operation ids, no sequence numbers, no transform.
The endpoints are already idempotent, which is precisely what makes a *desired
state* sufficient and an *operation log* unnecessary.

## What the first attempt missed

The first fix put the intents in `NotebookComments` and left the server read in
`/notes/+page.svelte`. The fold itself was right — `settlePending` already refused
to clear an intent the server had not caught up with — and every unit test passed.
The reader still saw the row flip back. The fold was never the problem:

- The **read half did not know about the intents.** The page could re-seed `kept`
  from the session cache on any refresh, and the components' `settle` then ran
  against a snapshot that described a state the reader had already left.
- The **intent half did not outlive its component.** Intents were component state,
  so a remount discarded them while `kept` still held the pre-mutation value.

Split ownership of one answer across two files is the defect. The reply is
structural: `ReadingController` owns the base, the intents, the ordering, and the
fold, and the components draw `pinned` / `setAside` from it. Nothing else writes
kept state, so there is no second half to disagree.

It is also the only way this is testable. The transport is injected, so
`readingController.test.ts` releases each response **by hand** and replays the
reader's actual click order — pin, unpin, then the kept read taken *before* the
unpin landing *after* it. The old suite could only prove the fold; it could not
say a word about ordering, which is where the bug lived.

### What the second pass found

Two claims in the paragraph above were still not proven, and one of them was
false.

- **The fence had no test.** The "lands out of order" case settled the *same*
promise twice: `older` was a reference to the only pending read, so the second
`settle` was a no-op on an already-resolved promise. Deleting the revision check
left all eight tests green. The case now holds two reads open and lands them
newer-first, and removing the fence fails it.
- **The widget never received the fold.** `/notes/+page.svelte` passed
`reading.kept` — the server base — while `NotebookComments` documented the prop
as already folded. An added pin therefore painted only after a round trip. The
page now passes the fold (`reading.pinned`), which is also what makes a browser
test able to click Pin and Unpin before any read answers.

The end-to-end proof is `tests/notebook.e2e.ts` ("…cannot put the pin back when
it lands last"): it parks every kept read, clicks pin then unpin, then releases
the unpin's read before the pin's. Response order is a decision, not a race, and
removing the fence makes the row reappear.

## Where this applies across the notebook

The principle is "the reader's unconfirmed work is a layer, reads are a base, and
read order is fenced". Applied to every write path the notebook has, it separates
into three groups. Measurements are from a throwaway benchmark on one machine: 500
notes, 637 KiB of body text, one simulated keystroke.

| Path | Shape before | Verdict |
|---|---|---|
| Pin / unpin a mark | Local overlay cleared by *any* arriving read; `busy` dropped a click during the round trip; intents died with the component | **Fixed.** `ReadingController` owns base + intents + ordering. A click is never dropped and a stale read cannot undo it. |
| Set aside a mark | Whole-list overlay cleared by *any* arriving read — the same race, one level up | **Fixed.** Same controller; a saved note's judgments go through it, a device-only note stays on this device with no server to race. |
| Attach / detach a source | `SourceDiscovery` already paints a per-item `pending`/`attached` intent before the round trip; the Sources list catches up one read later (~150 ms) | **Left alone.** The control the reader is looking at already shows intent. Duplicating the fold in the list would add a second owner for one set. |
| Create / edit / delete a note | `syncQueue` is local-truth-first: the draft list changes at once and a merged op queue drains to the server | **Already the intent model.** Nothing to reconcile — the server holds no list the client reads back. |
| Read kept material | Deduplicated by key only, so a pre-mutation snapshot could be applied after the mutation | **Fixed.** Fenced by mutation revision. |
| Backlinks scan | Resolved every link against every note: **409 ms per keystroke** at this size, and it re-runs on each body edit while the Links tab is open | **Fixed.** One title/id index per scan: **1.8 ms**, a 226x improvement. Guarded by a budget test. |
| `asStudyNote` for the whole list | Rebuilt on every keystroke | **Left alone.** 0.15 ms at this size. Optimising it would add memoisation machinery for no perceptible gain. |
| `store.sync` list copy | New array and new objects per keystroke | **Left alone.** 0.01 ms. |
| Library / palette search | Runs on the query, not on body keystrokes | **Already right.** |
| Body autosave | 400 ms debounce, merged per note | **Already right.** |

The ranking that mattered: **one cubic scan cost 3000x more than everything else
combined.** The responsiveness work was not a hundred small optimisations; it was
finding the one path whose cost grew with the square of the corpus, then fixing the
one interaction whose ordering was undefined.

## Consequences

### Positive

- The pin/unpin race cannot resurrect a pin: a snapshot from before the mutation
  is both fenced out of the cache and unable to clear an intent.
- A second click is never dropped; it changes what is sent next.
- The rule is testable without a browser: `pinnedWithPending` / `settlePending`
  are pure, and the fence is exercised by resolving deferreds out of order.
- The same two primitives cover attach/detach and set-aside, which have the same
  "mutate then re-read" shape.

### Negative

- Two new concepts on the notebook's hot path. A future reader must know that an
  intent outranks a read, or they will re-introduce the overwrite.
- `once` now has a `fence` argument that most callers ignore. The default must
  stay `0` or unfenced callers change behaviour.
- The fence is a page-level revision, not per resource, so an unrelated mutation
  also fences the note's kept read. That costs one extra round trip, never
  correctness.

### Neutral

- The pending layer is not durable. A reload mid-mutation shows server truth,
  which is bounded by one round trip and has no lost-write risk because the
  request is already in flight.
- Nothing changes on the server; the API contract already treats pin and unpin as
  idempotent end states.

## Alternatives considered

- **Disable the pin button while a request is in flight.** Rejected: it hides the
  race by discarding the reader's input. The reader clicks, nothing happens, and
  the row returns pinned — the same experience that prompted this ADR.
- **Refetch everything after each mutation and trust the last read.** Rejected: it
  is what failed. Ordering of reads is not guaranteed, and `once` deduplication
  made "the last read" an older snapshot.
- **Operational transform or a CRDT for note bodies and marks.** Rejected: it
  solves concurrent editing of the same text, which we do not have. Bodies are
  saved as debounced whole-note snapshots by one reader, so the conflict set is
  empty. Per §1 (Finite) we take the smallest model that makes the failure
  impossible.
- **Server-truth only, no optimistic paint.** Rejected: 100–250 ms per click on a
  control the reader uses while reading; it is the responsiveness the notebook is
  judged on.

## References

- `frontend/src/lib/notes/readingController.svelte.ts` and `readingController.test.ts`
  — the one owner, and the replay harness that drives response order by hand.
- `frontend/src/lib/notes/pendingSet.ts` and `.test.ts` — the intent fold.
- `frontend/src/lib/notes/intentQueue.svelte.ts` — paint, coalesce, send, settle.
- `frontend/src/lib/notes/readingCache.ts` and `.test.ts` — the read fence.
- `frontend/src/lib/studies/notebook/noteLinks.ts` — link index; `.scale.test.ts`
  holds the 150 ms budget that a returning cubic lookup would break.
- `frontend/src/lib/notes/NotebookComments.svelte`, `NotebookMargin.svelte` — the
  two consumers of the queue.
- `docs/data-model.md` — kept marks are append-only references to highlights.
