# ADR-0087: a page holds placements, not an item

> **Expired on 13 November 2026** by owner decision (`docs/curated-edition-design.md` §13).
> It governs the previous composition direction. A new ADR for the curated-edition engine
> will supersede it. Its stated status below is historical.

- **Status:** **accepted by the owner** (2026-11-11), **including the amendments** that follow a code review — the owner's ruling
  *"two layers, one edition… the showcase pages carry a lead, something else, and a reason to turn"* is the decision, and the
  record below states which of its claims are proved and which are conditions still to be met.
- **Accepted as:** the **decision** is doctrine — a page holds placements, breadth is earned, a deep page may carry one piece, and
  a refusal is priced. The **claims** are narrowed in "What this record over-claimed": two consumer-boundary failures are open
  (the production adapter attributes both regions to the page's item; the adapter computes `part`/`parts` per page), and until they
  close, this record does **not** claim that a shared page survives to the reader.
- **`falsifier:`** a shared page is proved only when a two-item page is composed, **persisted**, reopened through the production
  reader, and shows two correctly attributed pieces with their own titles, sources, text and continuations — and when a story
  that **opens** on another story's continuation page is drawn as part 1 of itself, headline visible exactly once.
- **Date:** 11 November 2026.
- **Related:** ADR-0060 (a short page whose material is spent is legal), ADR-0071 amendment 01 §3 (the banker serves the
  reading), `TASK-DK0341`, `TASK-DK0330`, `TASK-DK0340`.

## Context

The edition could not put two things on one page, and that single invariant is why a paper of fifteen pages and three stories read
as *"a copy-paste of articles with better filters."* Measured on `long-read` A4 before this decision:

- **13 of 15 pages** were two columns of one story, and **zero** pages held more than one item;
- page 6 had **437.0 column-px** of unconsumable space and the next story's opening was priced at **135.0** — the page did not
  take it, because `Page` carried one `item` and `check_contract` refuses a range against another item's body;
- `review.monotone` reported **thirteen consecutive two-column pages**.

The cause was structural: `contract.Page` was one item's page, `pagination.Fitted` was per item, and `paginate` was called once
per item.

## Decision

**A page is a sequence of placements and a break.** `Placement` carries what `Page` used to carry about one piece — its item, role,
blocks, ranges, passages, pictures, picture boxes, deferred blocks, repeats, used space, segment, head, identity, refusal and
proposal. `Page` keeps its `number`, the `reason` that ended it, its `placements`, and **derives** `used_px` (Σ), `overflow_px` and
`fits`.

Five rules follow, each with the falsifier that caught it:

1. **One placement is byte-identical to today's page.** The model change is proved a *move* by six published digests, unchanged
   with and without it.
2. **`owner` is keyed `(item, block)`, not by block index.** The key was safe only because it never spanned two bodies; it goes
   live the moment a page holds a second placement. `owner_rows` narrows it once for the three readers that keep their old
   signatures.
3. **The share rule prices the *part* that prints, never the whole block** — and it names its basis, because the first version of
   this record got the example wrong. A continued *tail* charged as a whole is the defect (third appearance tonight, after the
   boundary pass and the probe that produced a phantom 138%). **Page 13 was not one of those:** its last block is a **plate drawn
   at its declared 352.4px**, so `296.6 − 135.0 = 161.6 < 352.4` and the refusal is correct. The rule now returns
   `own_last_basis: picture-drawn | paragraph-tail | whole` and records both prices (`own_last_px`, `own_last_whole_px`), so a
   refusal says which of the three it priced. **The clause stands:** a page may not take an opening by pushing its own last block
   off — that moves air rather than removing it, which is the lesson of §"the falsifier that replaced mine".
4. **A movement is a property of the sheet.** `showcase | deeper | quiet | close`, derived from the placement count, the role and
   the step record. Putting it on a placement would let one sheet be two movements at once.
5. **A showcase page that carries no second placement says why** (`no-opening-to-carry`, with the day's own words). It is never
   demoted silently, and **breadth is never a quota**: a deep page may carry nothing but the article.

## The falsifier that replaced mine

The stated improvement was *"Σ free across the edition falls"*. That is arithmetically impossible: `Σ free = Σ capacity − Σ used`,
and a producer that **moves** text leaves `Σ used` unchanged — measured **1464.6 → 1464.6**. The falsifier that does move, and
the one that names the reader-visible fact:

> **pages that end short and could not take an available opening: 2 → 1**, target **0** wherever the share rule permits.

## Consequences

- `long-read` A4 page 6 now prints `item-09`'s head and first run (135.9px), recorded `page.opening-shared` / `page.opening-handed`.
- Every consumer that read "the page's item" now reads placements: `contract`, `reconcile`, `ledger`, `heads`, `fold`, `plan`,
  and the reader adapter (a region's blocks resolve against **the region's** item).
- The plan's pages equal the drawn sheets, including a **close page with rows and no regions** — the edition finally ends.
- Grid monotony is now **reported, not fixed**: `review.monotone` still counts fourteen consecutive two-column pages, and a
  placement cannot change it — only a stance or a device can.

## What this record over-claimed (corrected 2026-11-11, after a code review)

A review traced the consumers rather than trusting the ADR, and found four claims here that were **wider than the evidence**. Each
is corrected below; the decision itself stands.

### 1 · "Every consumer reads placements" — **not the production adapter**

`backend/app/services/compose_intent.py`'s `_placements()` still takes `story = str(page.get("item") or "")` **outside** its loop
over regions and resolves every region against it. A probe with one region of item A and one of item B produced **A, A**. The
development route was fixed; **the production edition-writing path was not.** A shared page that persists the wrong item is worse
than a page that cannot hold two, because the reader is told the wrong story owns the text.

*Witness required:* compose a real two-item shared page, **persist the edition**, reopen it through the production reader, and
assert each region's own title, source, item-version identity, text and continuation.

### 2 · "A region's blocks belong to the region" — true for blocks, **false for `part`/`parts`**

`fromPlan.ts` resolves a region's blocks against its own item, and still computes the page's `part`/`parts` from `page.item` and
assigns them to **every** region. So a story that **opens** on another story's continuation page is marked part 2 rather than part
1, and the reader that shows a title only on part 1 can hide the new story's headline. The existing shared-page fixture puts the
shared page first, which is exactly the case that cannot expose this.

*Witness required:* page 1 starts A, page 2 continues A **and opens B**, page 3 continues B — rendered, asserting B's headline and
source appear **once**, B's next page is marked its continuation, and no text or attribution crosses.

### 3 · "A showcase page that carries nothing says why" — **there is a path that relabels instead**

`steps.movement_for` has a fallback: an early page that wants breadth, with neither an `opening_refused` record nor a
`page.next-story-refused` step, returns `_quiet_or_deeper()`. Measured on a one-story front followed by its continuation: **front
movement `deeper`, no reason emitted.**

So a movement must distinguish three things, not one:

| | what it is |
|---|---|
| **intended movement** | the job the edition wanted the sheet to do (`showcase`, `deeper`, `quiet`, `close`) |
| **observed outcome** | how many placements landed, and what they are |
| **the reason** | why the intent was or was not met — no suitable opening existed, it did not fit, a picture took the room |

Without the first of those, a metric can improve by renaming the page.

### 4 · "The plan's pages equal the drawn sheets, including a close page" — **dev route only**

The production `_placements()` builds rows from regions, so a close-page plan with counts and no regions yields **0 placements**.
The close page draws in the **development** reader; the production path is unproved. The claim is narrowed to the surface it was
measured on.

### 5 · "A fall in total free space is arithmetically impossible" — **conserved only under this move's assumptions**

It is conserved when total capacity and total used space are unchanged — which is what a placement move does. Removing a page,
changing geometry or furniture, or reflowing text can move the totals. The measured **1464.6 → 1464.6** is evidence for *this* move,
not a law.

And **"target zero" needs a denominator**, or it becomes the new quota: for every short showcase page, report the candidate opening
considered, its real cost (heading, source, minimum useful body), the room available, whether sharing would preserve reading order,
the decision and its reason, and **the page as drawn**. Review the decision, not the counter.

## What this does not decide

- **How many columns a page takes** — that is the stance's, and it is what will move the monotony number.
- **Where the index sits and what its folio means** (`TASK-DK0340`): a numbered sheet whose rows resolve against the finished plan,
  reusing the `relocated` mechanism rather than inventing a second numbering.
- **The reader's panel model**: the adapter now draws a second body, and whether the product's page component should model
  placements natively is rung 4's question.
