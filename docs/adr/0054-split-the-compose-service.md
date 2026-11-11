# ADR-0054: Split the compose service at its seams

- **Status:** accepted
- **Date:** 2026-11-08
- **Deciders:** Dhruv Khatod
- **Related:** TASK-DK0170, ADR-0045, ADR-0047, ADR-0052, ADR-0053

## Context

`backend/app/services/compose.py` grew to 1,570 lines and one method,
`ComposeService.plan()`, held 530 of them. The growth was honest: each round of
work added a real rule — placement-aware claims (ADR-0052), the Contents
reservation and its refresh (ADR-0045, ADR-0053), the tile-set rule, the walker
termination guard. Each addition landed next to the one before it, in the
method that already knew the paper's whole state.

The cost is not line count. It is that five different jobs share one namespace
and one precondition: they all act on the `plan()` local variables. A reader
cannot answer "what does a hand-back need?" without reading selection, and a
change to selection's outputs silently re-parameterises the hand-back. The
hand-back's own signature was sixteen keyword arguments drawn from those locals.

The domain already has a seam vocabulary: `backend/app/composition/` holds the
pure rules, `backend/app/services/` holds the I/O and the decisions that need
rows. The split follows that vocabulary rather than inventing one.

## Decision

We will split the composer along the phases it already runs, one module per
phase, and keep the arrows pointing one way (`services` → `composition`).

| Module | Owns | Lines |
| --- | --- | --- |
| `services/compose.py` | the run: reads, the header, the order of the phases, the `Composed` value | 580 |
| `services/selection.py` | the layout walk: feed match, claim pre-filter, `select()`, rank, cap, blocks | 489 |
| `services/edition_writer.py` | the columns, and the order of the writes | 131 |
| `composition/feed.py` | what a section or block takes | 145 |
| `composition/items.py` | a read row as what a block holds, and a pending placement | 91 |
| `composition/contents.py` | reserve, fill, refresh | 236 |
| `composition/recovery.py` | the hand-back | 233 |

Four rules hold the split together:

1. **A phase takes what it needs as arguments and returns one value.**
   Selection returns `Selected`; the hand-back returns `Recovered`. No phase
   reads another's locals.
2. **The paper's clock and the source names are resolved once**, at the top of
   `plan()`, and passed down. A recovered item and a selected item cannot
   disagree about what time it is.
3. **Only the writer knows columns.** `item_row` and `cut_row` live in
   `edition_writer`, so a phase that needs a left-out row asks for one instead of
   writing the shape by hand.
4. **A shared value belongs to one module.** `Pending` (a placement awaiting its
   page) lives in `composition/items.py`, next to the conversion that fills it.

## Consequences

### Positive

- Each rule has a file. "Where does the duplicate rule live?" has one answer.
- The hand-back's signature shrank from sixteen locals to thirteen named
  arguments, and the caller that supplies them is the only place that reads them.
- `_feed_match` became `composition.feed.matches`, which closes a documented gap:
  `composition.pipeline.select` said "the caller owns source/tag resolution".
  The composition layer now owns it, and `services/source_tag_report.py` uses the
  same function instead of reaching into a service classmethod.
- Tests reach the phase they test: the reservation test calls
  `composition.contents.reserve`, the feed tests call `composition.feed.matches`.

### Negative

- One more import to follow when reading `plan()`. The module docstring lists the
  phases in the order they run, which is the map a reader needed anyway.
- Two probes monkeypatched `ComposeService._blocks_for_section` and
  `ComposeService.solve`; they now patch the module that owns the function. The
  probes measure policy, so they follow the policy, but a move is a diff.
- The hand-back still carries thirteen arguments. Grouping them into a value
  object would hide which of them change between the two solves, which is the
  interesting part.

### Neutral

- Behaviour is unchanged. All 1,554 backend tests pass before and after, and the
  composer version did not move: the paper is the same paper.

## Alternatives considered

- **Leave it, split later:** rejected. The task's own handoff reported the
  threshold twice, and the next rule added would have made the split harder.
- **Split `walk.py` (1,134 lines) at the same time:** rejected for this ADR. The
  walk is the hot geometry path and needs its own gate and its own evidence. It is
  a candidate for its own task.
- **Move `ComposeService.plan()` wholesale into a module:** rejected. A module
  with one 530-line function is a file split, not a seam: the preconditions move
  with the locals.
- **Group every phase's arguments into one `PlanState` object:** rejected. A
  mutable bag shared by five phases is the current problem wearing a name.

## References

- `docs/ARCHITECTURE.md` §5 (layers and contracts)
- `docs/composition.md` §2 (the pipeline), §6 (writes)
- ADR-0045 (Contents), ADR-0052 (placement-aware claims), ADR-0053 (Contents
  reservation)
- `backend/tests/test_hand_back_limits.py`, `backend/tests/test_contents_reservation.py`
