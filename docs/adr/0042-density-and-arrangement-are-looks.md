# ADR-0042: Density and arrangement come from looks, widths and presets

> **Expired on 13 November 2026** by owner decision (`docs/curated-edition-design.md` §13).
> It governs the previous composition direction. A new ADR for the curated-edition engine
> will supersede it. Its stated status below is historical.

| | |
|---|---|
| **Status** | Accepted |
| **Date** | 2026-11-01 |
| **Deciders** | Dhruv Khatod |
| **Related** | TASK-DK0099, TASK-DK0094, TASK-DK0076; ADR-0032, ADR-0039; `docs/composer-extensibility.md` §3 (E3, E6), §4, §8; `docs/looks-and-arrangement-design.md` §2, §9 |

## Context

The DK0075 design round asked for two capabilities: a denser paper (more
entry points, less "one story fills the page") and arranged layouts (more than
the six recipe patterns). Looks (ADR-0039) now give each block a dense or
airy presentation, and width gives each block a size.

## Decision

1. **No global density weight.** A count weight has no effect (the solve key
   sorts by drops first), and an entry-count target conflicts with
   `ENTRY_MAX_PER_PAGE` and with a lead page.
2. **The digest is a preset section** of `brief` or `line` blocks at full
   width. It adds no role and no style.
3. **A dominance penalty** applies only to `lead` and `story` blocks: a page
   where one placement covers more than a threshold of the rows scores worse.
   The threshold is measured on the ADR-0033 benchmark fixtures, then set.
4. **No `template` key.** Arrangement is a block's look and width, chosen by
   the reader or by the composer (Automatic), and the solver (TASK-DK0076).
   Curated starting points are layout presets: *Front page*, *Digest*,
   *Listening*, *What's on*.
5. A paper-level *Dense · Balanced · Airy* setting and drawn page areas are
   deferred. Drawn areas need their own ADR, because they reopen ADR-0032.

## Consequences

### Positive
- One lever per outcome: the look sets density, the width sets size.
- Presets give a good paper with no settings touched.

### Negative
- A reader who wants "everything denser" changes several blocks, until the
  deferred paper-level setting exists.

### Neutral
- The dominance threshold is an internal constant, not a setting.

## Alternatives considered

- **Entry-count target:** see Decision 1.
- **Curated templates as a new key:** a second way to say width.
- **Grid areas now:** reopens ADR-0032 before looks exist to fill the areas.

## References

- `docs/composer-extensibility.md` §4, §8
