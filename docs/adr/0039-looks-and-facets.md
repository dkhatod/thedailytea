# ADR-0039: Looks and facets

> **Expired on 13 November 2026** by owner decision (`docs/curated-edition-design.md` §13).
> It governs the previous composition direction. A new ADR for the curated-edition engine
> will supersede it. Its stated status below is historical.

| | |
|---|---|
| **Status** | Accepted |
| **Date** | 2026-11-01 |
| **Deciders** | Dhruv Khatod |
| **Related** | TASK-DK0091, TASK-DK0092, TASK-DK0093, TASK-DK0094; ADR-0017, ADR-0038; `docs/looks-and-arrangement-design.md` §2–§8, §11, §18 (D1–D3); `docs/paper-page-design.md`; `docs/page-contract.md` |

## Context

The composer prints an item in one of a few roles (`lead`, `story`, `brief`,
`panel`). A music, video, podcast or calendar source has no way to print as a
grid of covers, a compact list or an agenda. A reader also cannot say how big
a block should be. The owner asked for modular looks per source (for example,
covers with title and artist, or the same without covers) and for a reader to
choose where things go.

## Decision

1. **Facets.** Every item has one typed, derived view: title, subtitle, art,
   when, duration, place, badge. One adapter per item type builds it from
   stored fields only. The measure step and the page draw the same facet
   strings (RULE-006).
2. **Looks.** A closed catalogue: `story`, `brief` (existing), `line`, `row`,
   `tile` (generalises media panels) and `agenda`. Each has its own
   page-contract unit, line maxima and named type size. A block draws one look.
   Backend and frontend registries hold the same names; a parity test enforces
   it.
3. **Block width is a reader control (D1).** `Narrow`, `Half`, `Wide`, `Full`
   or `Automatic`. A role rule beats a width, and the reason says so. The
   `docs/paper-page-design.md` non-goal is reworded to "user-chosen *text*
   column counts", which is what it always meant (ADR-0017 rule 1).
4. **Additive schema-3 keys (D2).** Blocks gain optional `look` and `width`.
   An absent key keeps today's behaviour exactly. No schema 4.
5. **Facets are frozen on the placement (D3).** `display.look` and
   `display.facets` (short strings and the art box, never the body) are stored
   with each placement, so a past edition prints identically after an adapter
   changes.
6. **A group's header belongs to the entry that opens it.** An agenda entry
   carries its frozen day label (`display.day`) in the rows it was charged, so
   the reader draws a header without needing the owner's timezone on the wire.
7. **A block is drawn as one flow.** A look that charges its entries as a
   summed pixel total is drawn in one container per block, not one cell per
   entry: a per-entry share of a row would overlap its neighbours. A tile freezes
   the block's one aspect (`display.aspect`) so the page crops every picture to
   the box that was charged.

## Consequences

### Positive
- Any source type can print in any compatible look; new types add an adapter
  row, not a component.
- The reader controls look and width without positioning anything.
- Old layouts and old editions are untouched.

### Negative
- Four new looks mean four new measurements that must match CSS; each needs a
  browser calibration.
- Placements grow by a few short strings each.

### Neutral
- `COMPOSER_VERSION` rises to 8 with the new looks (TASK-DK0093).
- Every placement gains `display.presented_as`. It is additive, so the version
  does not rise for it: a reader of an older edition simply finds no key.

## As built (TASK-DK0094)

Two implementation choices the decision above did not settle, both made while
building the reader's menus:

1. **A width overrides a recipe's span; it does not filter recipes.** The
   solver still enumerates the six recipes and still scores them, but
   `spans_with_widths` replaces the span of each block the reader pinned. A
   recipe whose spans contradict a pin is not discarded, because a pin could
   otherwise leave no legal candidate and the section would drop its items.
   A narrower block leaves columns that the next block takes when it fits, so
   two `Half` blocks share a band with no new recipe.
2. **The role clamp is stated once.** `widths.resolve_width` floors a span at
   the resolved look's `min_span` and caps an authored rail at `RAIL_SPAN`.
   `because` is `role` when a role bound moved it and `too_narrow` when the
   look did. The walk and the solver call the same function, so the printed
   span and the frozen reason cannot disagree.

The save path validates both closed sets (`services.layouts`); `blocks_of`
still reads tolerantly, so a hand-edited layout prints Automatic instead of
failing. `test_unknown_look_refused_on_save` proves a bad value never reaches
a page.

**A layout gotcha worth recording:** the source card is a single `<form>`, and
the browser drops a nested `<form>` start tag. The look menu therefore renders
as a *sibling* of the card inside the same `<dialog>`. Putting it inside the
card rendered correct HTML on the server and then failed hydration with
`e.hasAttribute is not a function`, because the parsed DOM no longer matched
what Svelte expected.

## Alternatives considered

- **Per-source renderers:** a component per plugin breaks the closed look set
  and the page contract.
- **Facets derived at read time:** smaller rows, but an adapter fix would
  change what an old edition prints and break RULE-006.
- **Schema 4:** no existing field changes meaning; a bump would cost a
  migration and frontend types for nothing.
- **Free positioning:** rejected by `docs/paper-page-design.md`; drawn page
  areas are a later, separate ADR.

## References

- `docs/looks-and-arrangement-design.md` §18 (D1–D3, with reasons)
