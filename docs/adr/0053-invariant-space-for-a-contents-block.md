# ADR-0053: Invariant space for a Contents block

> **Expired on 13 November 2026** by owner decision (`docs/curated-edition-design.md` §13).
> It governs the previous composition direction. A new ADR for the curated-edition engine
> will supersede it. Its stated status below is historical.

- **Status:** accepted
- **Date:** 2026-11-07
- **Deciders:** Dhruv Khatod
- **Related:** TASK-DK0164, ADR-0019, ADR-0044, ADR-0045, ADR-0051, ADR-0052

## Context

A Contents block prints pointers to stories that later sections print in full
(ADR-0045). A pointer is an atomic page-contract unit: two headline lines at
most, with the page letter drawn inside the same line
(`docs/page-contract.md` §3, `POINTER_MAX_LINES`).

Today the block measures each entry from its own title
(`backend/app/composition/look_measure.py::contents_entry_px`): one headline
line or two, plus the entry gap. The page letter cannot grow the entry, so a
pointer does not change height when its target page appears.

The block's **total** height is still the sum over the entries that print. Both
the number of entries and their title lengths come from the solved paper. So
the paper decides the height of a block that itself affects where the paper
prints. That is a feedback loop:

1. The composer chooses Contents entries from the stories that print in full.
2. Those entries set the block's height.
3. The height changes the page space and the walk.
4. The walk changes which stories print in full, so back to step 1.

`docs/adr/0052` records that neither iteration direction is approved: rebuilding
the entries may cycle, and freezing the original entries can omit a newly placed
story. Bounded iteration needs a verified state machine, a practical work bound
and an atomic failure contract. The current service can reach this loop through
the placement hand-back, and
`backend/tests/test_dk0164_hand_back_contents_probe.py` reproduces a missing
entry today.

The composer does not need to search that loop. It can remove the loop: make the
Contents block's reserved height a function of the layout alone.

## Decision

We will reserve invariant space for a Contents block, so that its geometry never
depends on which stories print.

1. **The pointer stays one bounded metric unit.** Two headline lines at most,
   clipped at a word boundary with `…`, with the page letter inside the same
   line. This ADR adds no new unit, no new look and no new violation code.
2. **A long title keeps its taller row when the block has room.** The existing
   two-line clip is that taller variant. A block whose entries are all short
   simply prints short rows.
3. **The block reserves `max` × the two-line pointer unit.** The reservation is
   independent of the entries that print. A block that prints two of five
   entries reserves five. Unused rows stay empty, which ADR-0019 already
   accepts. The owner chose the worst case over a smaller declared budget: air
   in an index is not a defect, while a dropped tail entry or a clipped title
   is. A page that ends short is already legal and quotable.
4. **A Contents block never changes its height when an entry appears, changes
   page, or disappears.** Comment lines and other furniture inside the block
   are part of the reservation.
5. **The entry list is capped by the reservation.** If the entries do not fit,
   the tail is dropped and the internal cut records a structured reason. The
   composer never shrinks or re-measures a printed entry to make room.
6. **The reservation is one explicit number, computed once from layout facts.**
   The block carries `reserved_rows`; the measure uses it instead of summing
   entries. This keeps one interface for three inputs: the authored height when
   that field exists, `max`, and the collapse rule in rule 7.
7. **The reservation collapses to zero only on emptiness that no selection or
   placement can change.** It collapses when the block's own `max` is zero,
   when it names no `from` section, or when every named section matched no item
   version at all. A section that matched nothing cannot receive a placement
   hand-back either, because `_hand_back_target` requires the version to be in
   that section's matched set. So the collapse cannot revive the loop.
   A block that matched items but prints none keeps its reservation and prints
   empty rows: the reader sees a listing with no entries, not a phantom block.
   This also protects the page-contract entry-point rule, because a block that
   can never fill must not open a page on its own.

With rules 1–7 the Contents input, the placement result and the block height no
longer form a loop. The composer computes Contents **after** the walk from a
fixed reservation, and one pass decides the paper. The reconciliation state
machine in ADR-0052 no longer exists for Contents, so its cycle detection,
failed-pair ledger and atomic-failure contract apply only to any remaining
recovery work, not to pointers.

## Consequences

### Positive

- The Contents/placement feedback loop is gone by construction, not bounded by
  a retry rule. No new state, ledger or failure mode is needed for pointers.
- Deterministic: the same inputs give the same pointers and the same page
  letters, with no convergence question.
- The reader gets the taller variant for long titles that the owner asked for,
  and no title is clipped more than the existing two-line rule.
- The change is narrow: one reserved-row value per Contents block and a measure
  that reads it. No renderer, look, unit, API or schema change.

### Negative

- A Contents block with few entries wastes rows. For a block authored `max: 5`
  that prints two pointers, six rows stay empty.
- The collapse rule needs an eligibility fact at the point the block is built,
  so the block must carry its reservation. That is a small interface, not a
  pure measurement change, and it must be set in one place so the renderer and
  the checker cannot disagree.
- This is close to the "fixed maximum-space Contents reservation" that the
  owner set aside as the default direction. It is chosen now because it deletes
  the loop instead of trading space for a search. If the waste proves
  objectionable on real papers, the authored-height variant below recovers the
  space without bringing the loop back.
- A full reserved block can drop its tail entries. The reader sees fewer
  pointers than stories, with the same comment as any limited Contents block.

### Neutral

- Existing editions keep their stored pointers and heights. Stored shapes do not
  change.
- The reservation applies to a `contents` block only. Other looks keep their
  content-driven measurement.

## Alternatives considered

- **A taller variant chosen per entry, with no invariant reservation:** this is
  the owner's first preference and it is already the current behavior (one or
  two lines). It does not remove the loop: the set of entries still sets the
  block height. Rejected as a fix. Kept as a rendering rule.
- **One-line unit for every pointer, with truncation:** removes the loop and
  wastes the least space. It clips many real titles, which the owner rejected.
- **Reserve only when a hand-back actually occurred:** less waste, but the same
  compose input would then produce two different page geometries depending on
  whether recovery fired. That needs its own verification and re-introduces a
  second solve whose result must be proven consistent. Deferred, not rejected.
- **An authored block height for Contents, filling what fits:** compatible with
  rule 3 and likely better on real papers, and it matches the owner's separate
  request to restore authored block height for ordinary blocks. It needs that
  field and its own review first. Recommended follow-up.
- **Keep dynamic measurement and iterate to a fixed point:** requires the
  bounded state machine, a practical work bound and an atomic failure contract
  in ADR-0052. More machinery for a worse result, because space changes with
  content that the space affects.
- **Fail the edition when Contents cannot be reconciled:** this ADR makes that
  case unreachable for pointers, so failing an edition over a navigation block
  is not justified.

## Decisions on the review questions

**Reservation size: the worst case, `max` × two lines.** Air inside an index is
invisible; a truncated title or a missing entry is not. The waste is bounded and
small: a Contents block is a navigation device, not a section, and ADR-0019
already accepts a page that ends short. A smaller budget would convert a rare
weird failure into a routine visible one. Reclaiming the space is a question for
an authored height, not for a tighter default.

**An empty reservation collapses, but only on invariant emptiness.** A block
reserved for a section with no items at all would print empty rows on every
edition and could open a page that prints nothing, which the page contract
forbids. The collapse therefore uses the matched-version sets, not selection and
not placement: an empty matched set cannot become non-empty through a hand-back.
The degenerate authored cases collapse too: `max: 0`, or no `from` section named.

## Still open

- The authored-height value and whether the reader-facing editor exposes it.
  Until that field exists, the derived worst case is the only budget.
- The truncation text and whether a dropped tail entry is reported only
  internally or also in the paper's notes.
- Whether `reserved_rows` belongs on the block or in the block spec. Either is a
  narrow interface; the choice is a layering decision for the implementation
  review.

## References

- `docs/page-contract.md` §3 (pointer unit, `pointer_lines`), §4 (page budget)
- ADR-0019 (a page may end short), ADR-0045 (Contents entries name printed
  stories), ADR-0044 (a block's height), ADR-0052 (placement-aware claims and
  the reconciliation question this ADR narrows)
- `backend/app/composition/look_measure.py::contents_entry_px`,
  `backend/app/composition/page_bounds.py::POINTER_MAX_LINES`,
  `backend/app/composition/page_measure.py::pointer_headline`,
  `backend/app/composition/looks.py` (`contents`)
- `backend/tests/test_dk0164_hand_back_contents_probe.py` (reproduces the
  missing entry this ADR prevents), `backend/tests/test_compose_service.py`
  (Contents behavior), `backend/tests/test_dk0164_reconciliation_probe.py`
  (restricted-model evidence for the loop)
