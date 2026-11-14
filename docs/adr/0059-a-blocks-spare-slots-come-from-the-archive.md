# ADR-0059: A block's spare slots come from the archive, and never from the window's place

> **Expired on 13 November 2026** by owner decision (`docs/curated-edition-design.md` §13).
> It governs the previous composition direction. A new ADR for the curated-edition engine
> will supersede it. Its stated status below is historical.

- **Status:** accepted
- **Date:** 2026-11-08
- **Accepted:** 2026-11-08
- **Deciders:** Dhruv Khatod
- **Related:** TASK-DK0175; ADR-0044, ADR-0045, ADR-0047, ADR-0052, ADR-0056

## Context

The settings surface has offered a checkbox on every block since the layout
editor landed: **"Also use the archive"**, with a rule printed beside it —

> Also fill from the archive: an item older than 7 days that has never printed.
> Up to 3 more items can come from it. (`summary.ts`)

No composer code read `allow_archive`. The key was validated on save, stored,
round-tripped in three tests, and ignored by every pass. So the surface made a
promise the paper did not keep: a reader could tick the box, watch a rail print
one entry on a slow Monday, and conclude the setting was broken — because it was.

`docs/composition.md` §4 reserved a *section*-level `fallback: "older_items"`
for "slow-news days" and never built it. The flag readers already have is the
same idea at block scope, which is the scope that matters: "this rail is short,
let it reach further back" is a statement about one module, not about the paper.

## Decision

A block with `allow_archive: true` fills its spare slots from the archive, in a
pass that runs after assignment.

1. **The fill is a block's, and it runs after the blocks are assigned.** The
   ordinary pass cannot do it: it cuts everything outside the window at step 2
   (as it must, to count the window cuts) before it knows which block came out
   short. So `app/services/archive.py` fills after `blocks_for_section`, and it
   only appends. An item the window gave the block keeps its place.

2. **An archive item is an item outside the window that the paper has never
   shown.** Concretely: its window clock is older than the section's look-back,
   its `item_id` and `canonical_url` are not in the seen set, no other section
   claims it, and the block's own selection accepts it.

3. **The fill is inert on a section that repeats (`repeat: true`).** Such a
   section reprints by design, so "has never printed" says nothing about what it
   should print. Documented rather than refused, because `repeat` is author-only
   and never appears on the surface.

4. **A contents block refuses the flag.** A pointer names a story another
   section prints in full (ADR-0045 §3), so a contents block holds no items of
   its own to fill. `allow_archive: false` still validates: papers saved before
   this rule carry the key as `false` on every block, and refusing them would
   fail a valid save. The surface stops offering the checkbox on that look.

5. **The fill is bounded three ways**, so a small section cannot grow a page:
   the block's `max` (1 when absent, matching the sentence the surface prints),
   the section's `cap`, and the edition ceiling (`MAX_ITEMS_PER_EDITION`).

6. **A printed archive item is not a window cut.** The edition's
   `cut_window_count` drives a sentence on the paper ("N fell outside the
   window"), so the fill removes what it prints from the window-cut set. The
   item carries the included reason `archive` with `params.window`, never
   `within_window`: the reason says why the item is there, not where the
   placement went.

## Consequences

### Positive

- The control does what it says, and the sentence beside it is now a description
  of the code. `test_archive_fill.py` states the policy, `test_archive_compose.py`
  proves the wire, including the reason and the window count.
- A slow rail has a remedy the reader controls, per block, without changing the
  look-back for the whole section — which would also widen the section's other
  blocks.
- The reserved `fallback: "older_items"` idea lands in the shape that was asked
  for, at the scope a reader can reach. No model stage, no new section key.

### Negative

- Selection now has two passes over the same pool, and the second one must not
  be allowed to see an in-window item or a claimed one. The guards are explicit
  and tested one by one, but this is the area where the last three selection
  bugs lived, so it earns its own module and its own tests.
- An archive item prints behind fresher ones, so a block that fills from the
  archive reads as "the news, then an older piece". That is the intended
  priority; a reader who wanted the reverse would be asking for a different
  ranker.
- The fill is per block, so a section of four flagged blocks may take four old
  items. Bounded by `max` each, and named in the docs; not a page-level budget.

### Neutral

- No schema change: `allow_archive` already existed in `BLOCK_KEYS` and in the
  stored layouts. No migration.
- `COMPOSER_VERSION` does **not** move. It names the placement contract an
  edition was built under, and that contract is unchanged: the fill changes
  which items a flagged block takes, not how a part is indexed or drawn. Version
  9 stays reserved for the solver (`looks-and-arrangement-design.md` T6).
  Unflagged papers are byte-identical, so every existing test passes unmoved.
- The preview modes (`fullest`, `sketch`) already ignore the window, so the fill
  adds nothing there; the compose is the only caller that passes a real window.

## Alternatives considered

- **Remove the control instead.** Cheapest, and honest. Rejected by the owner:
  the feature is worth having, and the surface text was already written.
- **A section-level `fallback: "older_items"` key** (the reserved slot in
  `docs/composition.md` §4): rejected. It would fill whichever blocks came out
  short, so a reader could not keep one rail fresh and one rail historical —
  which is the case that motivates the feature.
- **Ignore the window inside `select()` with a `window_free` set.** Tried on
  paper and rejected: because assignment is positional, an exempted item at the
  tail of the ranked list lands in whichever block has spare capacity, not in
  the block that asked. It also needed the window count, the available count and
  the reason list patched in three places. The post-assignment fill touches one.
- **Fill anything never printed, at any age.** Rejected: a `24h` section could
  then print a two-year-old story, which contradicts the look-back the reader
  set beside it. The promise is "older than your window", not "anything".

## References

- `docs/composition.md` §2 step 7 (the fill), §5 (the `archive` reason)
- `docs/adr/0045` (contents pointers), `docs/adr/0044` (a block's height)
- `backend/app/services/archive.py`, `backend/tests/test_archive_fill.py`,
  `backend/tests/test_archive_compose.py`
- `frontend/src/lib/paper/summary.ts` (`describeArchive`), `layout.ts`
