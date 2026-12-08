# ADR-0013: The composer owns the page

> **Expired on 13 November 2026** by owner decision (`docs/curated-edition-design.md` §13).
> It governs the previous composition direction. A new ADR for the curated-edition engine
> will supersede it. Its stated status below is historical.

| | |
|---|---|
| **Status** | Proposed |
| **Date** | 2026-10-18 |
| **Related** | `docs/composer-design.md`; TASK-DK0015; ADR-0011; ADR-0012; `docs/composition.md` §2, §5; `docs/layout-and-rendering.md` §1–§4 |
| **Gated** | Yes — touches `backend/app/composition/` and the layout schema; supersedes parts of ADR-0011 and ADR-0012 |

## Context

ADR-0012 put pagination and pointer resolution inside the composer, because a
page assignment that the browser computes is not frozen. That reasoning is
sound and the code does not follow it yet. `edition_items` carries
`section_key` and `position`; the page plan is computed at render time in
`frontend/src/lib/layout/plan.ts` from the layout's `span` values, and heights
are guessed in `estimate.ts`. Two renders of one edition can differ.

The design work for TASK-DK0015 found four things that cannot be built inside
the current model without changing core facts:

1. **A newspaper's front page is a shop window.** One story per slot does not
   use it. Stories start on the front page and continue inside the paper.
   That requires a jump, and a jump needs a destination that may live in
   another section.
2. **Space is the constraint.** Blocks must shrink to their content, vanish
   when empty, and give room to the blocks above them. A fixed `cap` and a
   fixed `span` per module cannot express that.
3. **The reader must not be fooled.** Filler and holdovers mean old items can
   appear. That has to be a property of the composed output, not of a render.
4. **"Full page" must be provable.** It needs measurement at compose time,
   from a frozen type spec, not a browser guess.

Each of these pushes one decision earlier in the pipeline. Together they move
the whole page into the composer.

## Decision

**The composer produces the page. The user authors content, never geometry.**

We will:

1. **Replace modules with blocks.** A block declares content (`selection`),
   `max`, and `allow_archive`. It declares no span, no style, no position.
   The engine chooses the look from what arrived.
2. **Make a page budget a minimum.** A section declares a page count, or
   `"dynamic"` for the last section. Pages are never removed or reordered, and
   the composer may append at most one jump page per section per edition.
3. **Allocate across the whole paper.** Selection stays per-section and keeps
   its current order. Arrangement is a paper-wide solve: it may place a
   section's tail in a later section, and it shrinks the lowest-priority block
   first when a section overruns.
4. **Add three stages** to the closed stage list: the quality gate, the layout
   solve, and filler.
5. **Freeze type and geometry into the edition**: typeface (closed bundled
   set), size, leading, page size, margins. Measurement is a pure Python
   function of text and type spec.
6. **Judge an arrangement by one written objective**: six hard constraints,
   then four ranked soft goals (fill, hierarchy, rhythm, density), scored in
   integer arithmetic with fixed tie-breaks.
7. **Cap the quality bar by a fraction, not a score.** A ranker declares
   `keep_fraction`; swapping the ranker swaps its bar, so no threshold is left
   pointing at a ranker that no longer exists.
8. **Move the media display choice onto the source.** A source says whether its
   videos draw as thumbnails or as text. A block says which kinds it accepts,
   never how they draw.
9. **Remove pointer modules.** Jumps make them redundant; a contents line in
   the masthead, derived from stored placements, keeps the reader's signpost
   without a block that can point at nothing. This partially supersedes
   ADR-0012 by removing a stage.
10. **Age holdovers by content kind.** News lives 7 days or three editions;
    longform, video and audio live 30 days or eight. Ageing removes an item
    from competition, never from the record.
11. **Store one row per part, not one row per item.** Because the row is the
    placement, a story that continues is several rows. `edition_items` is
    therefore unique on `(edition_id, item_version_id)` only for rows with no
    `part`, and on `(edition_id, item_version_id, part)` for placed rows. Each
    part carries its own block range (`block_start`, `block_end`, inclusive),
    because a part that cannot say which text it prints is a row the renderer
    cannot draw without re-splitting the story at render time — which would
    un-freeze the edition.

## Consequences

### Positive

- One edition, one layout, on every device and every run.
- The front page can behave like a front page: many openings, tails inside.
- "Full page" becomes a testable assertion, not a hope.
- A user cannot build a bad page, because geometry is not theirs to set.
- Old content reaches the reader only with a label and a reason.
- The frontend loses `plan.ts`, `estimate.ts` and their tests, and gains a
  dumb renderer of stored rows.

### Negative

- The largest change to the composer since it was written: the per-section
  loop in `ComposeService.compose` becomes selection, then a paper-wide solve.
- A schema-2 layout loses its `style` on migration. Users with hand-written
  JSON lose a control they had; the engine's look replaces it.
- Bundled font metrics are a new maintenance surface, and a font we ship is a
  licence we carry.
- Adding a section can change which items are eligible for a jump, so an
  edition's lead can differ from yesterday's for a reason the user did not
  change.
- Two page-budget concepts (declared, and one appended jump page) are more to
  explain than one.

### Neutral

- `edition_cuts` keeps its shape; only new codes.
- No new table. The holdover pool is a query over cuts plus the seen set.
- Column mode still reads the same rows; it renders the frozen order.

## Alternatives considered

- **Keep per-section budgets and forbid cross-section jumps.** Rejected: the
  front page could then only continue into the Front section, which does not
  exist as a department. The front page would be limited to stories that fit.
- **Let sections grow freely and drop the dynamic-section rule.** Rejected:
  unbounded growth breaks finiteness, and a paper that grows on busy days
  cannot be budgeted or printed.
- **Compose in the browser, then store the result.** Rejected: measurement
  depends on platform fonts; the same pool would compose differently on two
  hosts, and a failed write would leave a half-edition.
- **Score threshold for the quality bar.** Rejected: scores are not comparable
  between rankers, so the setting would silently change meaning on a swap.
- **A `holdovers` table.** Rejected: it creates a second source of truth for
  "what has been printed", which `profile_item_seen` already owns.
- **Let the user choose block styles from the closed enum.** Rejected: most
  style/content pairs read badly, and a bad page is a permanent edition.
- **Fixed heights per module with clipping.** Rejected: it hides text. The
  design splits instead.
- **Keep pointer modules alongside jumps.** Rejected: two mechanisms for one
  job, and the hand-built one can point at a page that has no such placement.
  The masthead contents line keeps the signpost and cannot drift.
- **Let each block choose thumbnail or text.** Rejected: two blocks drawing
  from one channel could disagree, and the paper would contradict itself. The
  channel owns its look; the block owns what it accepts.

## References

- `docs/composer-design.md` (the design this ADR authorises)
- ADR-0011 (pages are the unit of layout), ADR-0012 (pagination and pointers
  are composer stages; this ADR removes its pointer stage)
- `docs/composition.md` §2 (pipeline), §5 (reason codes)
- `docs/extension-seams.md` §3 (the closed stage list, the closed style enum)
