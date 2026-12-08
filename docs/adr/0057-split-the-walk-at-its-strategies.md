# ADR-0057: Split the walk at its placement strategies

> **Expired on 13 November 2026** by owner decision (`docs/curated-edition-design.md` §13).
> It governs the previous composition direction. A new ADR for the curated-edition engine
> will supersede it. Its stated status below is historical.

- **Status:** accepted
- **Date:** 2026-11-08
- **Accepted:** 2026-11-08
- **Deciders:** Dhruv Khatod
- **Related:** TASK-DK0173, ADR-0018, ADR-0052, ADR-0054

## Context

`backend/app/composition/walk.py` grew to 1,134 lines and held five jobs: the
mutable walk state, three placement strategies (a grid of tiles, a pointer list,
a story split across pages), and the dispatch that decides which strategy runs
for which block. ADR-0054 split the *service* by phase and deliberately left this
module alone, because the walk is the hot geometry path and needed its own gate.

The call graph says the seam is real rather than cosmetic: every strategy calls
`open_page`, the row arithmetic (`fit`, `fit_part`), the budget helpers, and the
`Walk` object — and no strategy calls another strategy. One direction, no cycles.

The cost of leaving it is the same as ADR-0054 recorded for the service: a change
to the tile grid and a change to story splitting land in the same file, share one
namespace, and can only be understood by reading both.

## Decision

We will split the walk along that graph, one module per strategy, behind a stated
seam contract.

| Module | Owns | Lines |
| --- | --- | --- |
| `walk.py` | which strategy runs for which block, and how a section is fitted | 285 |
| `walk_state.py` | `Walk`, the page cursor, the row arithmetic, `open_page`, the budget helpers | 354 |
| `walk_tiles.py` | a grid of pictures: the largest printable set, then the tiles | 186 |
| `walk_entries.py` | the pointer list | 165 |
| `walk_story.py` | a story, and its parts when it splits | 263 |

The **seam contract**, so the next strategy has an obvious home:

- A strategy takes the walk and one block, appends placements, and returns the
  cursors it advanced.
- A strategy never decides what runs next, and never reads another strategy's
  state. Everything shared is in `walk_state`.
- `walk.py` is the only module that dispatches, and the only one that fits a
  section to its pages.
- Public names stay in `walk.py` (`Walk`, `BLOCK_LABEL`, `REASON_OPENING`,
  `walk_section`, `fit_section`) so `plan.py`, `layout.py` and the probes keep one
  import path.

## Consequences

### Positive

- A tile change and a story change are now separate reviews, with separate tests
  nearby (`test_dk0164_tile_probe.py`, `test_dk0164_no_fit_probe.py` for tiles;
  `test_walk_progress.py` for story continuation and page opening).
- `walk.py` reads as what it is: dispatch plus section fitting.
- The strategies name their own policy in their docstring, which is where a reader
  looks first ("one shared aspect, so the worst item sets every tile").

### Negative

- A strategy that needs something new shared must put it in `walk_state`, not
  beside the strategy. That is the price of no cycles, and it is the same rule
  ADR-0054 set for the service.
- Three probes reach into the walk by name: `inspect.getsource(place_tile)` and a
  frame-name check for `open_page`/`place_tile`. They follow the move (the probes
  measure policy, so they must address the code that holds it), but a move is a
  diff.
- Total lines rise by about 10% (module headers and explicit imports). The cost of
  a seam is real and was paid deliberately.

### Neutral

- Behaviour is unchanged. All 1,575 backend tests pass, `COMPOSER_VERSION` stays
  at 8, and the derived plans are identical: nothing in this ADR changes a page.
- `plan.py` imports `walk_section` and `fit_section` under their public names now
  instead of the private `_walk_section` / `_fit_section`. Two private names
  crossed a module boundary before; now they do not.

## Alternatives considered

- **Leave it and split later:** rejected — the same reasoning as ADR-0054, and the
  next layout investigation (page-budget-aware tiles) would have grown this file
  again.
- **One module per look (lead, brief, rail, panel, tile) rather than per
  strategy:** rejected. The looks share the story path; splitting by look would
  duplicate the split-across-pages code five times.
- **Make `Walk` immutable and pass a new state through every call:** rejected for
  now. It would remove `fork()`'s copy cost from the design, but the solver
  enumerates candidates by walking each one; that is a performance change with its
  own benchmark, not a file split.
- **Keep the private names (`_place_tile`, `_open_page`) so the probes need no
  edit:** rejected as a reason to keep a bad name. The probes were updated.

## References

- `docs/composer-design.md` §4 (the walk)
- ADR-0018 (a section carries the sheet the last one left), ADR-0052 (page opening
  must move the paper), ADR-0054 (the service split)
- `backend/tests/test_dk0164_tile_probe.py`,
  `backend/tests/test_dk0164_no_fit_probe.py`, `backend/tests/test_walk_progress.py`
