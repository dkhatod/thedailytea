# ADR-0147: A title opens the story it prints, and a contents row states its page

- **Status:** accepted (owner, 7 December 2026)
- **Date:** 2026-12-07
- **Deciders:** Dhruv Khatod
- **Related:** TASK-DK0564, ADR-0148 (a form route states its material), ADR-0088 (the curated engine's contracts), ADR-0094
  amendment 01 (an additive optional field needs no schema bump), ADR-0113 §4 (a page
  states its own shape), ADR-0141 (the contents describes the settled paper)

## Context

A reader presses a story's title to open it. On 7 December 2026, page 3 of a live
edition printed the lead's four-deck headline as an inert `h2`: the press did nothing,
while the deck's small `heading` below it opened the story. The cause is one function.
A section head is written by `flow.page_primitives.head_primitives`, which names no *column*
item, because a head names no block and no note (`write._NoItem`). The block renderer
puts the item on the `Item`, not on its parts, so the head's title reached the plan
with `item_id: null` — and `input.ts` opens an item only from a primitive that names
one. Three heads in that edition were dead (p3, p5, p25); the watch feature's title
card had the same hole.

The contents page had the second half of the same defect: its rows are pointers, and
the plan printed the page number in words without stating, as data, the page a reader
should turn to. Pressing a row did nothing.

Two facts were missing from the plan, and each is a different claim:

1. **What a press on this primitive opens.** The obvious fix was to stamp the head's
   title with `item_id`. That is wrong: `item_id` says which *piece* a primitive
   belongs to, and the critic reads a page's pieces by it
   (`critic/piece.blocks_of._key`: item, then group). Naming a head's title there
   enlarged the lead's piece from the headline's box and changed a real day's route:
   measured on `watching-2026-11-28`, the watching desk's `anime.grid` route fell to
   `route.fallback` (`routes: 3`, `shape: programme`). A make-the-title-clickable
   change must not re-cut the paper.
2. **Which page a pointer points at.** The contents already knows it (`pages`, the
   same map the row's page number is printed from) and throws it away at write time.

## Decision

We will state both facts on the plan, as data, and let the reader only draw them:

- **`Primitive.open_item_id`** — the item a press on this primitive opens. A head's
  title (`leadhead.head_parts`, every `role="title"` part) and a feature page's title
  card (`feature_page`, the watch feature) set it. It is the same distinction
  `picture_item_id` already makes for a picture: the item a primitive *serves*, not the
  item it *prints as part of*. The reader reads `open_item_id ?? item_id` for a
  heading, so a row's title keeps its one field.
- **`Primitive.page_ref`** — the page a press turns the reader to, stated by the
  contents row's own parts (name, number and page number) from `furniture.contents`,
  which resolves it from the map the row's printed number comes from. A row the
  edition gave no page states none, and a press on it goes nowhere.
- Both fields are additive and optional, so `SCHEMA_VERSION` stays 13 (ADR-0094
  amendment 01's rule) and a plan composed before them draws exactly as it did.
- The reader's one precedence rule: an item control wins over a page reference on the
  same primitive, because a paper that offers a story has already promised the story.
  A press on a title opens the read; a press on a contents row turns the page.
- **The same distinction in the judge**: a critic check that asks whether the lead was
  printed twice asks the plan's print record (`critic.reading.printed`), never how many
  primitives *name* the lead. `lead.not_repeated` counted title-role primitives naming the
  lead (`critic/checks.py`), so one story that printed once failed the axis for carrying a
  headline, a deck and a note; the check now fails a lead with two print groups (a feature
  and a row, or a feature and a pairing line) and passes a lead printed one way.

## Consequences

### Positive

- A reader can open the lead from its own headline, and turn to a desk from the
  contents, from data the plan already knew.
- The plan states a press's destination, so the critic, the parity rig and a second
  reader (print, screen reader) read the same fact; nothing is inferred from geometry.
- The paper composes byte-identically apart from the two new fields, because neither
  is a print claim. Proved by composing a live day before and after (27 differing
  leaves: 20 `page_ref`, and a role difference that the working tree's own style
  change already carried).

### Negative

- `lead.not_repeated` changes meaning for a style that declares it: a paper that prints the
  lead once now passes where it could fail before. No shipped style enables the axis (the
  house style declares only `score`), so no composed paper moves today; a judge that reads
  names where it meant prints is still a wrong judge.
- Two more optional fields on the largest contract in the engine, and a reader rule
  (`open_item_id ?? item_id`) that a contributor must know. It is stated in
  `page-plan.ts` beside both fields, in `Text.svelte` where the control is drawn, and
  here.
- An edition composed before this ADR keeps its dead titles: plans are immutable, so
  the fix reaches a reader with the next composed edition, not with a code change.

### Neutral

- `Primitive.page_ref` is a page *number*, not a sheet key: the plan states the number
  it prints, and `curated/reader.planKeyOfPage` is the one place a number becomes the
  camera's key (`P<n>`), the same function `planPages` mints keys with.

## Alternatives considered

- **Stamp the head title's `item_id`.** Simplest, and it fixes the press. Rejected:
  `critic/piece` reads `item_id` as membership, so it re-cuts real papers (measured
  above). One fact, one field; a press target is not a print.
- **Count `page.feats` pages in `lead.not_repeated`.** Rejected: a story that runs onto a
  second page states its feature on both (`flow/pour_section._begin`), so a long lead would
  read as printed twice.
- **Let the reader infer the target from `page.feats`.** No plan change, and it works
  for a page that prints one story. Rejected: the reader would decide which story a
  title names — the composer's job — and it would be wrong on a page that prints two.
- **Give the contents rows an `item_id` and jump from that.** A desk row names no
  item; it names a place in the paper.
- **Recompute stored plans on read.** Plans are immutable (`docs/data-model.md`), and
  a reader must be able to open yesterday's paper as it printed.

## References

- `backend/app/curated/contracts/page_plan.py` (`Primitive.open_item_id`,
  `Primitive.page_ref`)
- `backend/app/curated/flow/leadhead.py`, `flow/feature_page.py`,
  `flow/furniture/contents.py`, `flow/furniture/page_build.py`
- `frontend/src/lib/curated/primitives/Text.svelte`, `frontend/src/lib/reader/input.ts`
- `backend/app/curated/critic/checks.py` (`lead.not_repeated`)
- `backend/tests/test_curated_open_from_the_page.py`,
  `backend/tests/test_curated_lead_not_repeated.py`
- `frontend/src/lib/reader/contents-jump.input.test.ts`,
  `frontend/src/lib/reader/curated-controls.render.test.ts`
