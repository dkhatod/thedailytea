# ADR-0070: A body prints only when the paper can prove it is the whole post

- **Status:** accepted
- **Date:** 2026-11-09
- **Deciders:** Dhruv Khatod
- **Related:** TASK-DK0216; ADR-0043 (the `substack` plugin), ADR-0044
  (signed-in paid posts), ADR-0061 (a refused request is not an unreachable
  host), ADR-0037 (an item's own time axis), docs/plugins.md §3,
  docs/composition.md §2, docs/data-model.md §5

## Context

A paywalled publication hands out one post in two shapes: the whole text to a
reader who may read it, and a preview that stops mid-sentence to everyone else.
The plugin that reads a Substack source knows which shape it holds. Until now it
knew it for one function call and then forgot: the classification lived inside
`plugins/substack` and never reached the store, the curator or the composer.

Two consequences followed, and both were invisible in a stored edition.

1. **The proof had nowhere to live.** A reader who asks "was this paper allowed
   to print this?" had no record to consult. The only evidence was the plugin's
   filter, a decision made 20 minutes earlier on a fetch worker.
2. **The last step had no rule.** The edition read
   (`api/v1/editions._entry`) hands `payload["body"]` to the browser unchanged.
   Whatever the plugin stored is what a reader received. Nothing between the
   plugin and the page could refuse a body, so the only guard against half a
   story was a filter in the code that fetched it.

ADR-0043 chose the filter (drop paid posts by default), and ADR-0061 changed how
it fails when the archive that proves the audience cannot be read: it keeps what
it read and prints it, because a filter it cannot run must not empty a source.
That reading of the failure is what this ADR must now answer for.

## Decision

**We will store what the plugin knows about the paywall on the item version, and
the paper will print only a body it can prove is whole.**

1. **The claim.** A paywalled item type writes `payload.paywall`:
   `{state: "free" | "paid" | "unverified", body: "full" | "preview" |
   "unknown", audience: <the source's own word, or null>}`. `state` is the
   classification; `body` is the printability fact; `audience` is evidence and
   decides nothing. Absent means "this item type has no paywall" — every RSS,
   recipe and event item keeps printing exactly as it does today, and only a
   plugin that can meet a paywall writes the key. `app.composition.paywall` owns
   the vocabulary and the predicate; the plugin writes the literal keys and a
   contract test parses them back with that module, as `payload.starts_at` is
   pinned for the item time axis (ADR-0037).
2. **The rule.** An item prints when `body` is `full`. A free post's body is
   whole (the feed serves it whole). A paid post's body is whole only when the
   signed-in read returned **more of the post than the feed did**: the endpoint
   serves one of two shapes, the anonymous preview or the whole post (ADR-0044),
   so a login that is accepted but not entitled to this publication is answered
   with the same preview the feed carries. A response that repeats the feed, or
   is shorter, bought nothing and stays `preview` — the plugin proves nothing it
   cannot see. That post prints once the read really is longer, because refusing
   it would undo the feature that exists to bring a subscriber what they pay
   for. A preview does not print, and neither does a post marked `unverified`:
   a claim this module cannot read whole is `unverified` too, so a drifted
   payload can refuse an item but never permit one. Absence and an explicit
   `null` are different: an absent key is "this type has no paywall", a present
   `null` is malformed evidence and refuses.
3. **Where the rule is applied.** Three places, and they are the three places a
   body can escape:
   - the **pool** (`EditionReadRepo.load_pool`) applies it, because four passes
     read the pool independently (`select`, the archive fill, the hand-back, the
     sketch) and one of them forgetting the rule would print half a story. The
     pool is the printable supply; an unprintable item is not a candidate.
   - the **measure step** (`composition.items.block_item`) does not measure a
     body it cannot prove, so a caller that builds a block another way cannot
     give half a story a full page of room.
   - the **edition read** (`api/v1/editions._entry`) is the last gate, and the
     only one a browser is behind.
4. **Failure is counted, not guessed.** When the archive cannot be read — an
   error status, a body we cannot parse, or a transport error — the plugin
   catches it locally and stores every post it read as `unverified`/`unknown`;
   the run still succeeds (ADR-0061, unchanged). Only the feed's own failure
   fails the source. The paper refuses those posts, and the
   edition freezes the reason per source: `frozen_sources[alias].paywall =
   {printable, refused_paid, refused_unverified}`. A source with no claim at all
   keeps an unchanged snapshot. This supersedes ADR-0061's printing half: a lost
   proof no longer prints the post, it records the loss.
5. **The claim is content.** `paywall` joins `STABLE_FIELDS` in
   `app.composition.versions` and `CONTENT_HASH_VERSION` becomes 3, so a change
   in printability appends a version like any other content change. Without it
   the gate reads a stale proof: an item stored before the claim existed stays
   printable, a free post whose proof is lost stays printable, and a recovered
   proof is never written. An append-only store cannot do better than one extra
   version per stored item on its next fetch, which is what the version bump
   buys.
6. **The plugin no longer filters.** It classifies. The one exception is
   `include_paid` off, which keeps ADR-0043's promise not to *store* proven paid
   posts at all — the setting is about the store, and the paper's refusal is
   about the print. With `include_paid` on the previews are stored and refused,
   so the snapshot can say how many a source holds back.
7. **Two counts, two questions.** The edition's frozen
   `frozen_sources[alias].paywall` is the gate's tally over the items it loaded:
   an audit fact about the store. The preview's line is scoped to **a section** —
   its feed, its window, the paper's seen set — and rides on that section's fill
   reading (`held_back`), so a post that is old or already printed is never
   reported as held back from a paper that would not have used it.

## Consequences

### Positive

- An edition can answer "why did this source print nothing?" from frozen data:
  it held four posts and the paper could not prove any of them.
- One predicate, three gates, and a stored fact behind all of them. A future
  consumer of `item_versions` can ask the same question.
- `include_paid` without a login stops printing truncated posts. Half a story
  printed as if whole is the harm, and it was one setting away.

### Negative

- **A broken archive endpoint now empties a paywalled source.** With the default
  settings, the archive is the only proof that a post is free. This is the
  reading the owner chose over ADR-0061's fail-open filter: the failure is
  recorded, not printed. The preview says it in the reader's words — one line
  per source, beside the fill reading (`settings/paywall.ts`) — so a section
  that refused every post does not read as a broken source.
- `include_paid` without a login now prints nothing extra, so the setting's
  perceivable effect runs through the login. The settings copy says so.
- The classification is part of the content hash, so the first fetch after this
  lands appends one version per stored item. Append-only is kept; nothing is
  rewritten.
- The subscriber rule is deliberately stricter than ADR-0044's wording. It can
  refuse a post a paying reader could read, if Substack ever answers a
  truncated body that is longer than the feed's preview and no more; the
  evidence available to the plugin is "longer than anonymous", and a wrong
  refusal costs one story, while a wrong print shows half a story as whole.

### Neutral

- No migration. `frozen_sources` is free-form JSONB, and the source snapshot was
  already the place a source's compose-time facts are frozen.
- Item search still reads `item_versions.payload` directly. A stored preview is
  searchable in the reader's own notebook, as it was before; the preview's text
  is what the publication serves to everyone, so this is not a paywall leak.
- A feed whose links the plugin cannot read at all (`/p/<slug>`) yields only
  `unverified` posts, so that source prints nothing until the plugin learns the
  shape. The preview names the count and the source; the log already warns.

## Alternatives considered

- **A composition reason code (`cut_paywalled`) per item.** Rejected: the pool
  is the one gate the four passes cannot bypass, and an itemised cut row would
  need the item *in* the pool to name it. It would also write one row per
  section that matched the item, for a decision no reader can act on.
- **Refuse every paid post, including a subscriber's full copy.** Rejected: it
  supersedes ADR-0044 for no reader's benefit — the reader paid for that body,
  and the body is complete.
- **Keep printing previews and stamp them `paywall_unverified`.** Rejected by
  the owner: a truncated story printed as if whole is the thing to remove, and
  the mark would be a footnote under a body that ends mid-sentence.
- **Filter in the plugin and keep nothing.** Rejected: it returns the exact
  situation this ADR fixes — the decision would again be a plugin's, and the
  edition would have no proof to show.
- **A one-vendor field (`substack_audience`).** Rejected: the rule is about the
  body, not about Substack. Any paywalled plugin can write the same claim.

## References

- `plugins/substack/substack/__init__.py` — the writer of the claim
- `backend/app/composition/paywall.py` — the vocabulary and the predicate
- `frontend/src/lib/settings/paywall.ts`, `FillFact.svelte` — the reader's words
  for a refusal, beside the section that is short
- `backend/tests/test_paywall.py`, `backend/tests/test_paywall_pipeline.py`,
  `backend/tests/test_edition_preview.py`,
  `frontend/src/lib/settings/paywall.test.ts`
- ADR-0043, ADR-0044, ADR-0061, ADR-0037
