# ADR-0011: Pages are the unit of layout

> **Expired on 13 November 2026** by owner decision (`docs/curated-edition-design.md` §13).
> It governs the previous composition direction. A new ADR for the curated-edition engine
> will supersede it. Its stated status below is historical.

| | |
|---|---|
| **Status** | Accepted |
| **Supersedes** | The viewport-scoped reading of decision #4 (the 12-column flow grid) |
| **Related** | `docs/decisions.md` #4, #20; `docs/layout-and-rendering.md`; `docs/composition.md` |
| **Gated** | Yes — blocks sub-project 4 planning |

## Context

Decision #4 established a 12-column flow grid scoped to the viewport, with
sections taking a `span` of 1 to 12 and flowing into rows. That works for a
scrolling reading UI, which was the MVP's stated ambition. It does not support
four things the design now needs:

1. **Print that matches reading.** A viewport grid that reflows cannot produce
   the same output on screen and on paper.
2. **Page identity for continuation.** "Continued on A3" has no meaning if
   there is no A3 — if the "page" is whatever the viewport happens to show.
3. **A spread view.** Two facing pages require pages.
4. **Frozen page assignment in editions.** An immutable edition must not
   reflow when a reader changes their window size or their theme's font.

The pressure that forced the issue was the front-page jump, the directory
module, and the mobile fallback. Each of them, looked at closely, is a
statement about a page: *this story ran off this page*, *this pointer targets
another page*, *this page is not rendered here*. Without pages, all three are
decorative labels on a single flow.

## Decision

A layout is **Paper → Section → Page → Module → Slot**.

- A **section** owns a selection rule and a fixed page count. Sections are the
  units the reader navigates by.
- A **page** is a fixed portrait geometry. Pages do not reflow; they scale.
- A **module** is a block inside a page, with a `style` and a 12-column `span`.
  Position is fixed; size is dynamic.
- A **slot** is one item's placement inside a module.

The 12-column grid is scoped to a page, not to the viewport. The grid rules
themselves are unchanged — no dense packing, no free-form positioning. Only
the reference frame moved.

**Page counts are declared, not derived.** A section's `pages` is a fixed
array. The composer fills it; it does not add or remove pages. The one
exception is the last section in layout order, which may declare a dynamic
template, because nothing follows it and its growth cannot displace a page the
reader has already learned.

**Column mode** is a second renderer over the same `edition_items`, not a
separate layout. It is the mobile default and an explicit toggle everywhere.
Print uses page geometry only.

## Consequences

**Positive**
- Print output and page-mode output share dimensions; there is no separate
  print layout to maintain.
- Page assignment can be frozen into editions, satisfying principle 3
  ("Composed, not streamed"). An edition from last month renders as it did.
- The spread and zoom views become possible; each is a view of a page, not a
  reflow of a grid.
- Spatial memory becomes possible per paper. A reader learns that A is the
  front, B is the catch-up, and the shape holds edition to edition.
- Column mode falls out for free — it reads the same rows.
- Empty pages compose cleanly: a page with nothing to show renders an empty
  state rather than disappearing, so the map stays intact on quiet days.

**Negative**
- Schema v2 migration is required. Schema-1 layouts are converted on read by
  placing their sections onto pages in order.
- The layout JSON grows. Sections have `pages`, pages have `modules`, and each
  module needs a declared `cap`.
- Presets become page-count-specific. The Daily is a 6-page paper; a 7-page
  Daily is a different preset. This is accepted because presets are shareable
  and most users will not author their own.
- "Responsive" changes meaning. Pages scale down rather than reflowing; below
  the mobile breakpoint the reader falls back to column mode. This is a real
  behavioral change, not just an implementation detail.
- The composer's job grows. Selection is no longer the whole story; page
  assignment becomes part of composition.

**Neutral**
- The renderer needs page-aware components (page, spread, gutter), but the
  item-level renderers themselves are unchanged.
- The section editor grows a page-count field. This is the field that makes
  the section-form editor more expensive to build; see `docs/ARCHITECTURE.md`
  §8 (open items) and decision #15.

## Alternatives considered

**1. Keep the viewport grid, add a separate print view.**
Rejected. Two layouts to maintain, and the printed edition and the read
edition would diverge over time. It also leaves continuation, spreads, and
zooming unbuilt — the print view would be a printout of a feed.

**2. Keep the viewport grid, add abstract "page markers" for continuation.**
Rejected. A page marker without a page is a label on a scrolling column.
"Continued on A3" would point to a section of the flow, not a page, and the
directory module's promise (*this entry is not on this page*) would be
unverifiable. The design would still be, fundamentally, a feed with arrows.

**3. Fixed page geometry only for print; keep reading as a flow.**
Rejected. This is the split that produces the worst of both worlds: a paper
that looks like a newspaper when printed and like a blog when read. The
product's premise — *an edition is a thing you hold* — depends on the read
surface being the same object as the printed one.

**4. Reflowing grid with CSS `@page` and `break-inside`.**
Rejected. `@page` applies to print only; it does not give the reading DOM a
concept of "this page." Frozen page assignment would not survive.

**5. Make pages variable-size based on content.**
Rejected. Variable pages mean variable spatial memory: A1 is a different shape
on a busy day than a quiet one, and the reader cannot learn the paper. The
section's page count is a promise, not a result.

## References

- `docs/decisions.md` #4 (superseded reading), #20 (this decision), #22 (The
  Wire's ceiling, which depends on this decision)
- `docs/layout-and-rendering.md` — schema v2, presets, rendering modes
- `docs/composition.md` — pagination as a stage (see ADR-0012)
- `docs/extension-seams.md` — page geometry is a core fact, not a seam
