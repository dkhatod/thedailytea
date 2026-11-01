# ADR-0039: Looks and facets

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
