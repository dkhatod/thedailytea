"""The register: every named element of the composition engine, its consumer and its evidence.

S2 (`docs/studies/s2-vocabulary.md`, ADR-0072 amendment 01) judged 139 elements and wrote the
decision in prose. The review of S2 (Q82) found the flaw in that record's admission rule: an
absence in four snapshots is not evidence that a safeguard is unnecessary, because a ledger error
is absent precisely when the pages are right. So the register carries two axes:

* `decision` — S2's judgement: `kept`, `amended`, `dropped`, `proposal`;
* `kind` — what the code can show now, in the review's four classes, and the two a register of
  this size needs:

| kind | means | what it licenses |
|---|---|---|
| `observed` | in a **bound** artifact: a current record whose plan still hashes as claimed | keep |
| `exercised` | a test names this spelling, so removing the code changes that test | keep |
| `necessary` | removing it changes a required behaviour or explanation | keep, at zero |
| `proposed` | not implemented | not a safeguard |
| `historical` | a study name, or a kept name, the code no longer has | nothing |
| `missing` | implemented and nothing proves it; its counterexample is named | the agenda |

The review's rule is why `proposed` is rare: **implemented but absent from this corpus is not
`proposed`**. It is `necessary`, or it is `missing` with a test named. A `proposed` row here is
vocabulary that does not exist yet.

`SPINE` is S2's 139 elements in the study's order. The vocabulary the tree grew after S2
(families `M`-`Q`, triaged by consumer) plus `R`, the three things that are not built, is
`vocabulary_growth.py`: S2's record is frozen and that table is not, so they do not share a
lifetime. `entries()` is the two joined. One
`Code` per spelling, never one per element: `ledger.count` and `ledger.drawn.count` carry their
own evidence, because grouping them would prove neither that both exist nor that they behave
alike.

`witness` is one of four things: `bound: <artifact>` for an observed spelling, a test function for
an exercised one, a one-line reason for a necessary or historical one, and the counterexample a
missing one needs. A row that lies about its witness is caught by
`backend/tests/test_composition_vocabulary.py`, which resolves each form against the tree.
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import Final

#: S2's decision per element.
KEPT: Final[str] = "kept"
AMENDED: Final[str] = "amended"
DROPPED: Final[str] = "dropped"
PROPOSAL: Final[str] = "proposal"
TRIAGE: Final[str] = "triage"

#: The review's four classes, and the two the register adds for names the code has left behind and
#: for implemented vocabulary nothing yet proves.
OBSERVED: Final[str] = "observed"
EXERCISED: Final[str] = "exercised"
NECESSARY: Final[str] = "necessary"
PROPOSED: Final[str] = "proposed"
HISTORICAL: Final[str] = "historical"
MISSING: Final[str] = "missing"

KINDS: Final[tuple[str, ...]] = (OBSERVED, EXERCISED, NECESSARY, PROPOSED, HISTORICAL, MISSING)

#: Who reads each family, or what it protects. A family's rows share one consumer; a row that
#: ever needs its own says so there.
FAMILY_CONSUMER: Final[dict[str, str]] = {
    "A": "the segmenter's record; `accounting` counts every kind",
    "B": "the page's `unresolved` list and the drawer's seam evidence",
    "C": "the exclusion record: what a reader does not see, and why",
    "D": "the page's `reason`, printed in its folio",
    "E": "the gate: a finding not in RECORDED_CODES blocks the build",
    "F": "the gate: a page-level failure a reader would meet as a defect",
    "G": "the running head and the folio's cue",
    "H": "the device record: what printed, what was withheld, and why",
    "I": "the ledger: the plan and the drawn page reconciled against the source",
    "J": "the close page's rows, the lead's reason and the plan's constraints",
    "K": "the gate: whether a capture counts as evidence at all",
    "L": "the plan a surface draws",
    "M": "the ledger's plan and drawn findings: a page prints only if it reconciles",
    "N": "the drawn-page findings that refuse a cue or a continuation the page cannot keep",
    "O": "the folio's page count and the gate page's finding filter",
    "P": "the exclusion record: an accepted repeat or divider, never one for the other",
    "Q": "the picture's fit and deferral decision, and a fetch failure the next run retries",
    "R": "nothing yet: not implemented",
}

@dataclass(frozen=True)
class Code:
    """One spelling, its class, and the thing that shows it.

    `emitter` is asked of a `missing` row and answers one question: does any module outside this
    register name this code? `False` means no check was ever written for it, so `missing` — "no
    test reaches it" — understates the defect: the code is a claim about code that does not exist.
    It is `True` for every other class, where the question does not arise: an `exercised` row is
    proved by a test that made the code appear, and `historical`, `proposed` and `necessary` rows
    say in their own class that nothing emits them or that nothing needs to.

    A hand-written field can lie, so `test_composition_vocabulary.py` recomputes it from the tree
    and fails when the two disagree, in either direction.
    """

    code: str
    kind: str
    witness: str
    emitter: bool = True


@dataclass(frozen=True)
class Row:
    """One element: S2's family, S2's decision, and the evidence per spelling."""

    family: str
    decision: str
    codes: tuple[Code, ...]

    @classmethod
    def one(cls, family: str, decision: str, code: str, kind: str, witness: str) -> Row:
        """The row for the common element that has one spelling. Most of the register."""
        return cls(family, decision, (Code(code, kind, witness),))


SPINE: Final[tuple[Row, ...]] = (
    # A · the segmenter's record; `accounting` counts every kind
    Row.one('A', KEPT, 'lede', OBSERVED, 'bound: image-heavy/contract-a4.json'),
    # A · the segmenter's record; `accounting` counts every kind
    Row.one('A', KEPT, 'section', OBSERVED, 'bound: image-heavy/contract-a4.json'),
    # A · the segmenter's record; `accounting` counts every kind
    Row.one('A', KEPT, 'sponsor', OBSERVED, 'bound: image-heavy/contract-a4.json'),
    # A · the segmenter's record; `accounting` counts every kind
    Row.one('A', KEPT, 'closing', OBSERVED, 'bound: image-heavy/contract-a4.json'),
    # A · the segmenter's record; `accounting` counts every kind
    Row.one('A', PROPOSAL, 'other', OBSERVED, 'bound: a plan key `other`'),
    # B · the page's `unresolved` list and the drawer's seam evidence
    Row.one('B', KEPT, 'boundary.lede-start', EXERCISED,
      'test_boundaries_come_from_the_payloads_own_structure'),
    # B · the page's `unresolved` list and the drawer's seam evidence
    Row.one('B', KEPT, 'boundary.section', EXERCISED,
      'test_boundaries_come_from_the_payloads_own_structure'),
    # B · the page's `unresolved` list and the drawer's seam evidence
    Row.one('B', KEPT, 'boundary.sponsor', EXERCISED,
      'test_boundaries_come_from_the_payloads_own_structure'),
    # B · the page's `unresolved` list and the drawer's seam evidence
    Row.one('B', KEPT, 'boundary.item-title', EXERCISED,
      'test_boundaries_come_from_the_payloads_own_structure'),
    # B · the page's `unresolved` list and the drawer's seam evidence
    Row.one('B', KEPT, 'boundary.closing', EXERCISED,
      'test_boundaries_come_from_the_payloads_own_structure'),
    # B · the page's `unresolved` list and the drawer's seam evidence
    Row.one('B', KEPT, 'boundary.closing-link-line', OBSERVED,
      'bound: image-heavy/contract-a4.json'),
    # B · the page's `unresolved` list and the drawer's seam evidence
    Row.one('B', PROPOSAL, 'boundary.sponsor-end', MISSING,
      'test_a_sponsor_unit_that_never_ends_is_not_a_boundary'),
    # B · the page's `unresolved` list and the drawer's seam evidence
    Row.one('B', KEPT, 'boundary.unresolved', EXERCISED,
      'test_a_boundary_the_rules_cannot_establish_is_reported_not_invented'),
    # B · the page's `unresolved` list and the drawer's seam evidence
    Row.one('B', KEPT, 'boundary.divider', EXERCISED,
      'test_the_accounting_balances_with_a_deleted_divider'),
    # B · the page's `unresolved` list and the drawer's seam evidence
    Row.one('B', AMENDED, 'boundary.duplicate-figure', HISTORICAL,
      'replaced by picture.identity-uncertain (ADR-0075 amd 2)'),
    # B · the page's `unresolved` list and the drawer's seam evidence
    Row.one('B', PROPOSAL, 'boundary.held', HISTORICAL,
            'a held page is segment.held, not a boundary: boundary.* is within one item (Q84)'),
    # C · the exclusion record: what a reader does not see, and why
    Row.one('C', KEPT, 'excluded.sponsor', EXERCISED,
      'test_a_banner_before_the_first_paragraph_is_an_excluded_sponsor'),
    # C · the exclusion record: what a reader does not see, and why
    Row.one('C', AMENDED, 'exclude.sponsor-copy', EXERCISED,
      'test_paid_copy_and_prompts_are_excluded_by_their_own_evidence'),
    # C · the exclusion record: what a reader does not see, and why
    Row.one('C', KEPT, 'excluded.divider', HISTORICAL,
      'replaced by separator.divider; never interchangeable'),
    # C · the exclusion record: what a reader does not see, and why
    Row.one('C', KEPT, 'excluded.duplicate-figure', HISTORICAL,
      'replaced by picture.repeat; never interchangeable'),
    # C · the exclusion record: what a reader does not see, and why
    Row.one('C', KEPT, 'segment.held', EXERCISED,
      'test_a_thin_furniture_page_is_recorded_not_silently_dropped'),
    # D · the page's `reason`, printed in its folio
    Row.one('D', KEPT, 'break.capacity', EXERCISED,
            'test_a_one_line_remainder_moves_the_cut_not_the_block'),
    # D · the page's `reason`, printed in its folio
    Row.one('D', KEPT, 'break.widow', EXERCISED,
      'test_a_thin_furniture_page_is_recorded_not_silently_dropped'),
    # D · the page's `reason`, printed in its folio
    Row.one('D', KEPT, 'break.stranded-heading', EXERCISED,
      'test_a_heading_is_not_left_at_the_foot_of_a_page'),
    # D · the page's `reason`, printed in its folio
    Row.one('D', KEPT, 'break.single-block', EXERCISED,
      'test_a_block_taller_than_a_page_is_placed_alone_and_recorded'),
    # D · the page's `reason`, printed in its folio
    Row.one('D', KEPT, 'break.source-exhausted', OBSERVED, 'bound: image-heavy/contract-a4.json'),
    # D · the page's `reason`, printed in its folio
    Row.one('D', KEPT, 'break.segment-start', EXERCISED,
      'test_a_thin_page_that_opens_its_own_piece_folds_into_the_page_before'),
    # D · the page's `reason`, printed in its folio
    Row.one('D', KEPT, 'break.picture-deferred', EXERCISED,
      'test_a_picture_that_does_not_fit_defers_and_the_page_ends_at_the_gap'),
    # D · the page's `reason`, printed in its folio
    Row.one('D', KEPT, 'break.heading-alone', EXERCISED,
      'test_a_heading_that_cannot_fit_beside_its_block_still_finishes'),
    # D · the page's `reason`, printed in its folio
    Row.one('D', KEPT, 'break.orphan-opener', EXERCISED,
      'test_a_lead_in_mark_moves_down_with_the_material_it_introduces'),
    # D · the page's `reason`, printed in its folio
    Row.one('D', PROPOSAL, 'break.folded', OBSERVED, 'bound: image-heavy/contract-a4.json'),
    # D · the page's `reason`, printed in its folio
    Row.one('D', PROPOSAL, 'break.balanced', EXERCISED,
      'test_a_balance_move_moves_the_picture_and_the_quote_with_their_block'),
    # D · the page's `reason`, printed in its folio
    Row.one('D', PROPOSAL, 'break.block-too-tall', MISSING,
      'test_a_block_taller_than_a_page_carries_its_own_reason'),
    # E · the gate: a finding not in RECORDED_CODES blocks the build
    Row.one('E', KEPT, 'pagination.block-overflows', EXERCISED,
      'test_a_block_taller_than_a_page_is_placed_alone_and_recorded'),
    # E · the gate: a finding not in RECORDED_CODES blocks the build
    Row.one('E', KEPT, 'pagination.picture-deferred', EXERCISED,
      'test_a_front_picture_that_would_leave_no_paragraph_defers_to_the_next_page'),
    # E · the gate: a finding not in RECORDED_CODES blocks the build
    Row.one('E', KEPT, 'pagination.picture-shrunk', EXERCISED,
      'test_the_picture_yields_before_the_text_does'),
    # E · the gate: a finding not in RECORDED_CODES blocks the build
    Row.one('E', KEPT, 'pagination.picture-below-floor', EXERCISED,
      'test_a_wide_screenshot_with_no_name_prints_once'),
    # E · the gate: a finding not in RECORDED_CODES blocks the build
    Row.one('E', KEPT, 'pagination.front-short', EXERCISED,
      'test_the_phone_front_records_the_numbers_when_it_cannot_take_a_paragraph'),
    # E · the gate: a finding not in RECORDED_CODES blocks the build
    Row.one('E', KEPT, 'pagination.short-page', EXERCISED,
      'test_a_page_that_would_hold_one_short_line_is_rebalanced'),
    # E · the gate: a finding not in RECORDED_CODES blocks the build
    Row.one('E', KEPT, 'pagination.budget-exhausted', EXERCISED,
      'test_pagination_refuses_rather_than_looping_when_it_cannot_advance'),
    # E · the gate: a finding not in RECORDED_CODES blocks the build
    Row.one('E', KEPT, 'pagination.no-progress', EXERCISED,
      'test_a_block_taller_than_a_page_is_placed_alone_and_recorded'),
    # E · the gate: a finding not in RECORDED_CODES blocks the build
    Row.one('E', KEPT, 'pagination.heading-orphaned', EXERCISED,
      'test_a_heading_followed_by_an_oversized_block_still_finishes'),
    # E · the gate: a finding not in RECORDED_CODES blocks the build
    Row.one('E', KEPT, 'pagination.picture-box-mismatch', EXERCISED,
      'test_a_rendered_picture_box_that_differs_from_the_plan_is_a_finding'),
    # E · the gate: a finding not in RECORDED_CODES blocks the build
    Row.one('E', DROPPED, 'pagination.short-column', HISTORICAL,
            'dead declaration, removed from RECORDED_CODES; emitted by nothing'),
    # E · the gate: a finding not in RECORDED_CODES blocks the build
    Row.one('E', DROPPED, 'pagination.image-shrunk', HISTORICAL,
      'stale study name; the code is pagination.picture-shrunk'),
    # E · the gate: a finding not in RECORDED_CODES blocks the build
    Row.one('E', DROPPED, 'pagination.page-overflows', HISTORICAL,
      'stale study name; the code is page.over-box'),
    # F · the gate: a page-level failure a reader would meet as a defect
    Row('F', KEPT, (
        Code('page.thin.accidental', EXERCISED,
              'test_a_page_the_browser_drew_over_its_box_refuses_a_fold_the_plan_allows'),
        Code('page.thin.by-design', EXERCISED,
              'test_a_thin_last_page_of_story_material_keeps_its_sheet'),
    )),
    # F · the gate: a page-level failure a reader would meet as a defect
    Row.one('F', KEPT, 'page.folded', EXERCISED,
            'test_a_one_line_page_folds_into_the_previous_page'),
    # F · the gate: a page-level failure a reader would meet as a defect
    # An emitter is necessary and not sufficient: this row claimed a check that could not fire,
    # because the guard compared `content_w` with `text_w` and both page boxes have them equal
    # (DK0328). It measures the width the body DRAWS at now — `furniture.page_grid(...).measure_w`
    # — and a one-column A4 reading page fires while a two-column page of the same material does
    # not. The study's amendment still asks for the page's own `remainder_use` beside it; the
    # contract does not read that field, and this row does not claim it does.
    Row.one('F', AMENDED, 'page.unbalanced', EXERCISED,
      'test_a_reading_page_set_narrower_than_its_box_reports_the_widths_it_left'),
    # F · the gate: a page-level failure a reader would meet as a defect
    # F · the gate: a page-level failure a reader would meet as a defect
    # The pin named a story, and the story was updated before the edition printed: the current
    # version prints and the drift is a record, not a refusal (TASK-DK0334). A reader can produce
    # it today — two versions of one item and a pin that names the item — and the row's witness is
    # the fixture that does exactly that.
    Row.one('F', KEPT, 'pin.version-newer', EXERCISED,
      'test_a_pin_that_names_an_item_prints_the_version_the_pool_holds_and_states_the_drift'),
    # F · the gate: a page-level failure a reader would meet as a defect
    # One code, two consumers, and both say the same thing: the page's own reason says why the
    # sheet exists, and the index's `showcase_reason` says the sheet's reason to be a showcase is
    # that it is the index (TASK-DK0340, ADR-0087). The paper produces it today — a planned
    # edition always gains the sheet, held stories or none — and the witness is the test that
    # asserts the sheet and its folio with nothing held (`contract.py` reasons the page,
    # `steps.py` reasons its movement). A fixture-only consumer would say so here; neither is.
    Row.one('F', KEPT, 'page.index', EXERCISED,
      'test_an_edition_with_nothing_held_still_has_an_index_sheet'),
    Row.one('F', KEPT, 'page.orphan-opener', EXERCISED,
      'test_the_measured_long_read_mark_and_its_section_are_one_unit'),
    # F · the gate: a page-level failure a reader would meet as a defect
    Row.one('F', KEPT, 'page.over-box', EXERCISED,
      'test_a_page_rendered_taller_than_its_box_is_a_finding'),
    # F · the gate: a page-level failure a reader would meet as a defect
    Row.one('F', KEPT, 'page.furniture-mismatch', EXERCISED,
      'test_a_short_furniture_reserve_is_a_finding'),
    # F · the gate: a page-level failure a reader would meet as a defect
    Row.one('F', KEPT, 'page.furniture-reserve-long', EXERCISED,
      'test_a_reserve_longer_than_one_snapshot_prints_is_recorded_not_fatal'),
    # F · the gate: a page-level failure a reader would meet as a defect
    Row.one('F', KEPT, 'page.jump-missing', EXERCISED,
      'test_a_page_that_ends_mid_story_prints_its_cue_and_the_snapshot_says_so'),
    # F · the gate: a page-level failure a reader would meet as a defect
    Row.one('F', PROPOSAL, 'page.jump-mismatch', MISSING,
      'test_a_cue_that_names_the_wrong_page_is_a_finding'),
    # F · the gate: a page-level failure a reader would meet as a defect
    Row.one('F', KEPT, 'page.close', OBSERVED, 'bound: image-heavy/contract-a4.json'),
    # F · the gate: a page-level failure a reader would meet as a defect
    Row.one('F', DROPPED, 'page.opening', HISTORICAL,
      "stale study name; a front page's reason is its break reason"),
    # G · the running head and the folio's cue
    Row.one('G', KEPT, 'identity.mixed', EXERCISED,
      'test_a_mixed_page_names_both_pieces_of_material_and_opens_the_second'),
    # G · the running head and the folio's cue
    Row.one('G', KEPT, 'opener.repeated', OBSERVED, 'bound: long-read/contract-a4.json'),
    # G · the running head and the folio's cue
    Row.one('G', KEPT, 'deck.repeated-in-note', EXERCISED,
      'test_a_deck_the_body_does_not_print_still_prints'),
    # G · the running head and the folio's cue
    Row.one('G', KEPT, 'ledger.identity', EXERCISED,
      'test_the_ledger_refuses_a_running_title_that_is_not_the_first_blocks'),
    # G · the running head and the folio's cue
    Row.one('G', KEPT, 'running_title', OBSERVED, 'bound: a plan key `running_title`'),
    # G · the running head and the folio's cue
    Row.one('G', KEPT, 'jump_in', OBSERVED, 'bound: a plan key `jump_in`'),
    # G · the running head and the folio's cue
    Row.one('G', KEPT, 'jump_out', OBSERVED, 'bound: a plan key `jump_out`'),
    # G · the running head and the folio's cue
    Row.one('G', AMENDED, 'cue-suppression', EXERCISED,
      'test_only_the_page_states_a_cue_so_a_reader_actually_meets_it'),
    # G · the running head and the folio's cue
    Row.one('G', KEPT, 'page.section', OBSERVED, 'bound: a plan key `section`'),
    # G · the running head and the folio's cue
    Row('G', KEPT, (
        Code('note', OBSERVED, 'bound: a plan key `note`'),
        Code('drop_cap_block', OBSERVED, 'bound: a plan key `drop_cap_block`'),
        Code('is_stub', EXERCISED, 'test_a_stub_alone_does_not_count_as_the_front_start'),
    )),
    # G · the running head and the folio's cue
    Row.one('G', KEPT, 'plate_block', EXERCISED,
      'test_the_plate_is_never_the_excluded_metadata_image'),
    # G · the running head and the folio's cue
    Row.one('G', AMENDED, 'identity', OBSERVED, 'bound: a plan key `identity`'),
    # G · the running head and the folio's cue
    Row.one('G', KEPT, 'identity_block', OBSERVED, 'bound: a plan key `identity_block`'),
    # G · the running head and the folio's cue
    Row('G', KEPT, (
        Code('LABELS', NECESSARY,
              'author of page.running_title for a piece with no title; no counterexample'),
        Code('own_title', NECESSARY, 'author of page.running_title; no counterexample'),
    )),
    # G · the running head and the folio's cue
    Row.one('G', AMENDED, 'remainder_use', OBSERVED, 'bound: a plan key `remainder_use`'),
    # G · the running head and the folio's cue
    Row('G', DROPPED, (
        Code('page.devices', HISTORICAL,
             'the page copy was removed in 7efbef8; read the edition-level `devices`'),
        Code('page.structure', HISTORICAL,
             'the page copy was removed in 7efbef8; read the edition-level `structure`'),
    )),
    # H · the device record: what printed, what was withheld, and why
    Row.one('H', KEPT, 'figure.number-with-context', EXERCISED,
      'test_a_quantity_with_context_is_printed_with_its_clause'),
    # H · the device record: what printed, what was withheld, and why
    Row.one('H', KEPT, 'figure.withheld', EXERCISED, 'test_a_bare_year_is_not_promoted'),
    # H · the device record: what printed, what was withheld, and why
    Row.one('H', KEPT, 'figure.no-number-in-source', EXERCISED,
      'test_a_sparse_item_withholds_the_gestures_instead_of_inventing_them'),
    # H · the device record: what printed, what was withheld, and why
    Row.one('H', KEPT, 'quote.verbatim-sentence', OBSERVED, 'bound: long-read/contract-a4.json'),
    # H · the device record: what printed, what was withheld, and why
    Row.one('H', KEPT, 'quote.no-verbatim-sentence', EXERCISED,
      'test_a_lead_without_a_quotable_sentence_withholds_the_quote'),
    # H · the device record: what printed, what was withheld, and why
    Row('H', KEPT, (
        Code('plate.lead-image', MISSING,
             'counterexample: a plan whose plate device printed', emitter=False),
    )),
    # H · the device record: what printed, what was withheld, and why
    Row('H', KEPT, (
        Code('plate.no-image', MISSING, 'counterexample: a sparse plan with no plate',
             emitter=False),
    )),
    # H · the device record: what printed, what was withheld, and why
    Row('H', KEPT, (
        Code('plate.already-in-body', MISSING, 'counterexample: a picture already in the body',
             emitter=False),
    )),
    # H · the device record: what printed, what was withheld, and why
    Row.one('H', KEPT, 'device.withheld-for-space', OBSERVED,
      'bound: image-heavy/contract-a4.json'),
    # H · the device record: what printed, what was withheld, and why
    Row.one('H', AMENDED, 'continuation.multi-page', EXERCISED,
      'test_a_multi_page_edition_says_only_that_it_runs_past_one_page'),
    # H · the device record: what printed, what was withheld, and why
    Row.one('H', AMENDED, 'continuation.not-enough-substance', EXERCISED,
      'test_a_sparse_item_withholds_the_gestures_instead_of_inventing_them'),
    # I · the ledger: the plan and the drawn page reconciled against the source
    Row('I', KEPT, (
        Code('ledger.count', EXERCISED,
              'test_a_plan_that_declares_coverage_and_emits_nothing_is_a_finding'),
        Code('ledger.drawn.count', EXERCISED, 'test_a_two_page_block_without_a_record_is_refused'),
    )),
    # I · the ledger: the plan and the drawn page reconciled against the source
    Row('I', KEPT, (
        Code('ledger.extra', MISSING, 'test_a_block_the_source_lacks_is_a_finding'),
        Code('ledger.drawn.extra', EXERCISED,
              'test_a_drawn_block_the_source_lacks_is_a_finding'),
    )),
    # I · the ledger: the plan and the drawn page reconciled against the source
    Row('I', KEPT, (
        Code('ledger.missing', EXERCISED, 'test_a_source_block_the_plan_drops_is_a_finding'),
        Code('ledger.drawn.missing', EXERCISED, 'test_a_source_block_the_dom_drops_is_a_finding'),
    )),
    # I · the ledger: the plan and the drawn page reconciled against the source
    Row('I', KEPT, (
        Code('ledger.order', EXERCISED, 'test_a_plan_that_reorders_two_blocks_is_a_finding'),
        Code('ledger.drawn.order', EXERCISED,
              'test_a_drawn_order_that_differs_from_the_source_is_a_finding'),
    )),
    # I · the ledger: the plan and the drawn page reconciled against the source
    Row('I', KEPT, (
        Code('ledger.order-across-pages', EXERCISED,
              'test_the_ledger_names_a_page_whose_picture_is_drawn_behind_the_next_paragraph'),
        Code('ledger.drawn.order-across-pages', EXERCISED,
              'test_the_ledger_names_the_same_jump_in_the_drawn_document'),
    )),
    # I · the ledger: the plan and the drawn page reconciled against the source
    Row('I', KEPT, (
        Code('ledger.text-missing', EXERCISED, 'test_an_emptied_paragraph_is_a_finding'),
        Code('ledger.drawn.text-missing', EXERCISED,
              'test_an_emptied_drawn_paragraph_is_a_finding'),
    )),
    # I · the ledger: the plan and the drawn page reconciled against the source
    Row('I', KEPT, (
        Code('ledger.text-truncated', EXERCISED,
              'test_a_paragraph_replaced_by_a_sentence_is_a_finding'),
        Code('ledger.drawn.text-truncated', EXERCISED, 'test_a_drawn_fragment_is_a_finding'),
    )),
    # I · the ledger: the plan and the drawn page reconciled against the source
    Row('I', KEPT, (
        Code('ledger.text-mismatch', EXERCISED,
              'test_a_plan_paragraph_replaced_by_a_sentence_is_a_finding'),
        Code('ledger.drawn.text-mismatch', EXERCISED,
              'test_the_ledger_reconciles_what_the_renderer_draws'),
    )),
    # I · the ledger: the plan and the drawn page reconciled against the source
    Row('I', KEPT, (
        Code('ledger.picture-missing', EXERCISED,
              'test_a_plan_that_declares_coverage_and_emits_nothing_is_a_finding'),
        Code('ledger.drawn.picture-missing', EXERCISED,
              'test_a_drawn_picture_removed_is_a_finding'),
    )),
    # I · the ledger: the plan and the drawn page reconciled against the source
    Row('I', KEPT, (
        Code('ledger.picture-url-mismatch', EXERCISED,
              'test_a_changed_image_url_in_the_plan_is_a_finding'),
        Code('ledger.drawn.picture-src-mismatch', EXERCISED,
              'test_a_changed_image_src_in_the_dom_is_a_finding'),
    )),
    # I · the ledger: the plan and the drawn page reconciled against the source
    Row('I', PROPOSAL, (
        Code('ledger.duplicated', EXERCISED, 'test_a_block_printed_twice_is_a_finding'),
        Code('ledger.drawn.duplicated', EXERCISED,
              'test_a_two_page_block_without_a_record_is_refused'),
    )),
    # I · the ledger: the plan and the drawn page reconciled against the source
    Row('I', PROPOSAL, (
        Code('ledger.items-missing', EXERCISED, 'test_a_plan_list_with_no_rows_is_a_finding'),
        Code('ledger.drawn.items-missing', EXERCISED,
              'test_a_drawn_list_with_no_rows_is_a_finding'),
    )),
    # I · the ledger: the plan and the drawn page reconciled against the source
    Row('I', PROPOSAL, (
        Code('ledger.items-mismatch', EXERCISED, 'test_a_plan_list_with_changed_rows_is_a_finding'),
        Code('ledger.drawn.items-mismatch', MISSING,
              'test_a_drawn_list_with_changed_rows_is_a_finding'),
    )),
    # I · the ledger: the plan and the drawn page reconciled against the source
    Row('I', PROPOSAL, (
        Code('ledger.picture-extra', MISSING, 'test_a_plan_picture_the_source_lacks_is_a_finding'),
        Code('ledger.drawn.picture-extra', MISSING,
              'test_a_drawn_picture_the_source_lacks_is_a_finding'),
    )),
    # I · the ledger: the plan and the drawn page reconciled against the source
    Row('I', PROPOSAL, (
        Code('ledger.picture-duplicated', EXERCISED,
              'test_two_plan_pictures_of_one_occurrence_is_a_finding'),
        Code('ledger.drawn.picture-duplicated', EXERCISED,
              'test_two_drawn_pictures_of_one_occurrence_is_a_finding'),
    )),
    # I · the ledger: the plan and the drawn page reconciled against the source
    Row('I', PROPOSAL, (
        Code('ledger.picture-identity-unstated', EXERCISED,
              'test_a_plan_picture_with_no_identity_is_a_finding'),
        Code('ledger.drawn.picture-identity-unstated', MISSING,
              'test_a_drawn_picture_with_no_identity_is_a_finding'),
    )),
    # I · the ledger: the plan and the drawn page reconciled against the source
    Row('I', KEPT, (
        Code('ledger.repeat-not-in-source', EXERCISED,
              'test_a_figure_whose_value_is_not_in_its_cited_block_is_a_finding'),
        Code('ledger.drawn.repeat-not-in-source', EXERCISED,
              'test_a_drawn_repeat_the_source_does_not_carry_is_a_finding'),
    )),
    # I · the ledger: the plan and the drawn page reconciled against the source
    Row('I', KEPT, (
        Code('ledger.repeat-unlabelled', MISSING, 'test_a_plan_repeat_with_no_label_is_a_finding'),
        Code('ledger.drawn.repeat-unlabelled', EXERCISED,
              'test_the_drawn_quote_must_match_the_source_and_carry_its_label'),
    )),
    # I · the ledger: the plan and the drawn page reconciled against the source
    Row('I', PROPOSAL, (
        Code('ledger.repeat-missing', EXERCISED,
              'test_a_plan_repeat_that_prints_nowhere_is_a_finding'),
        Code('ledger.drawn.repeat-missing', MISSING,
              'test_a_drawn_repeat_the_plan_claims_is_a_finding'),
    )),
    # I · the ledger: the plan and the drawn page reconciled against the source
    Row('I', PROPOSAL, (
        Code('ledger.omission-unstated', EXERCISED,
              'test_a_plan_omission_with_no_reason_is_a_finding'),
        Code('ledger.drawn.omission-unstated', EXERCISED,
              'test_a_drawn_omission_the_close_page_does_not_name_is_a_finding'),
    )),
    # I · the ledger: the plan and the drawn page reconciled against the source
    Row('I', KEPT, (
        Code('ledger.unsupported-kind', EXERCISED,
              'test_an_unknown_block_kind_is_a_finding_not_silence'),
        Code('ledger.drawn.unsupported-kind', EXERCISED,
              'test_a_drawn_block_of_an_unknown_kind_is_a_finding'),
    )),
    # I · the ledger: the plan and the drawn page reconciled against the source
    Row('I', KEPT, (
        Code('ledger.drawn.identity', EXERCISED,
              'test_a_drawn_page_named_for_the_wrong_block_is_a_finding'),
    )),
    # I · the ledger: the plan and the drawn page reconciled against the source
    Row('I', KEPT, (
        Code('missing-binding', NECESSARY,
              'the gate refuses a capture with no sidecar; counterexample missing'),
    )),
    # J · the close page's rows, the lead's reason and the plan's constraints
    Row.one('J', AMENDED, 'held.not-in-this-edition', EXERCISED,
      'test_a_held_item_names_the_edition_not_a_slice'),
    # J · the close page's rows, the lead's reason and the plan's constraints
    Row.one('J', PROPOSAL, 'held.omitted-for-space', EXERCISED,
      'test_a_held_list_page_survives_and_names_every_held_story'),
    # J · the close page's rows, the lead's reason and the plan's constraints
    Row.one('J', KEPT, 'close.spent', EXERCISED,
      'test_a_multi_page_close_carries_something_and_says_what'),
    # J · the close page's rows, the lead's reason and the plan's constraints
    Row.one('J', KEPT, 'close.folded', EXERCISED, 'test_a_one_page_edition_has_no_close_page'),
    # J · the close page's rows, the lead's reason and the plan's constraints
    Row.one('J', KEPT, 'lead.most-paragraphs', OBSERVED, 'bound: image-heavy/contract-a4.json'),
    # J · the close page's rows, the lead's reason and the plan's constraints
    Row.one('J', AMENDED, 'text.verbatim', OBSERVED, 'bound: image-heavy/contract-a4.json'),
    # J · the close page's rows, the lead's reason and the plan's constraints
    Row.one('J', AMENDED, 'body.once', OBSERVED, 'bound: image-heavy/contract-a4.json'),
    # J · the close page's rows, the lead's reason and the plan's constraints
    Row.one('J', KEPT, 'range.kept', OBSERVED, 'bound: image-heavy/contract-a4.json'),
    # J · the close page's rows, the lead's reason and the plan's constraints
    Row.one('J', AMENDED, 'context.preserved', OBSERVED, 'bound: image-heavy/contract-a4.json'),
    # K · the gate: whether a capture counts as evidence at all
    Row.one('K', KEPT, 'current', MISSING, 'counterexample needed'),
    # K · the gate: whether a capture counts as evidence at all
    Row.one('K', KEPT, 'not-captured', MISSING, 'counterexample needed'),
    # K · the gate: whether a capture counts as evidence at all
    Row.one('K', KEPT, 'unbound', EXERCISED,
      'test_a_snapshot_that_cannot_be_trusted_is_reported_not_reconciled_to_zero'),
    # K · the gate: whether a capture counts as evidence at all
    Row.one('K', KEPT, 'stale-plan', EXERCISED,
            'test_a_snapshot_drawn_from_another_plan_is_not_evidence'),
    # K · the gate: whether a capture counts as evidence at all
    Row.one('K', KEPT, 'stale-surface', EXERCISED,
      'test_a_changed_surface_invalidates_the_record_too'),
    # K · the gate: whether a capture counts as evidence at all
    Row.one('K', KEPT, 'stale-pages', EXERCISED, 'test_a_page_count_mismatch_is_stale'),
    # K · the gate: whether a capture counts as evidence at all
    Row.one('K', KEPT, 'stale-sidecar', MISSING,
            'counterexample: test_a_stale_sidecar_is_reported_not_shown'),
    # K · the gate: whether a capture counts as evidence at all
    Row.one('K', KEPT, 'chrome-mismatch', EXERCISED, 'test_a_short_furniture_reserve_is_a_finding'),
    # L · the plan a surface draws
    Row('L', KEPT, (
        Code('schema', OBSERVED, 'bound: a plan key `schema`'),
        Code('title', OBSERVED, 'bound: a plan key `title`'),
        Code('label', OBSERVED, 'bound: long-read/contract-a4.json'),
        Code('renderer', OBSERVED, 'bound: a plan key `renderer`'),
    )),
    # L · the plan a surface draws
    Row.one('L', KEPT, 'lead', OBSERVED, 'bound: image-heavy/contract-a4.json'),
    # L · the plan a surface draws
    Row('L', KEPT, (
        Code('devices', OBSERVED, 'bound: a plan key `devices`'),
        Code('structure', OBSERVED, 'bound: image-heavy/contract-a4.json'),
    )),
    # L · the plan a surface draws
    Row.one('L', AMENDED, 'constraints', OBSERVED, 'bound: a plan key `constraints`'),
    # L · the plan a surface draws
    Row('L', KEPT, (
        Code('held', OBSERVED, 'bound: image-heavy/contract-a4.json'),
        Code('held_omitted', OBSERVED, 'bound: a plan key `held_omitted`'),
    )),
    # L · the plan a surface draws
    Row.one('L', KEPT, 'segments', OBSERVED, 'bound: a plan key `segments`'),
    # L · the plan a surface draws
    Row.one('L', AMENDED, 'unresolved', OBSERVED, 'bound: a plan key `unresolved`'),
    # L · the plan a surface draws
    Row.one('L', KEPT, 'exclusions', OBSERVED, 'bound: a plan key `exclusions`'),
    # L · the plan a surface draws
    Row.one('L', AMENDED, 'accounting', OBSERVED, 'bound: a plan key `accounting`'),
    # L · the plan a surface draws
    Row.one('L', KEPT, 'pagination', OBSERVED, 'bound: a plan key `pagination`'),
    # L · the plan a surface draws
    Row.one('L', KEPT, 'pages', OBSERVED, 'bound: a plan key `pages`'),
    # L · the plan a surface draws
    Row('L', KEPT, (
        Code('reason', OBSERVED, 'bound: a plan key `reason`'),
        Code('ranges', OBSERVED, 'bound: a plan key `ranges`'),
        Code('passages', OBSERVED, 'bound: a plan key `passages`'),
        Code('pictures', OBSERVED, 'bound: a plan key `pictures`'),
        Code('used_px', OBSERVED, 'bound: a plan key `used_px`'),
        Code('fits', OBSERVED, 'bound: a plan key `fits`'),
        Code('shrunk', OBSERVED, 'bound: a plan key `shrunk`'),
        Code('overflow_px', OBSERVED, 'bound: a plan key `overflow_px`'),
    )),
    # L · the plan a surface draws
    Row('L', KEPT, (
        Code('counts', OBSERVED, 'bound: image-heavy/contract-a4.json'),
        Code('archive', OBSERVED, 'bound: image-heavy/contract-a4.json'),
        Code('list', OBSERVED, 'bound: a plan key `list`'),
    )),
    # L · the plan a surface draws
    Row.one('L', KEPT, 'section_opener', OBSERVED, 'bound: a plan key `section_opener`'),
    # L · the plan a surface draws
    Row('L', PROPOSAL, (
        Code('regions', OBSERVED, 'bound: a plan key `regions`'),
        Code('wide', OBSERVED, 'bound: a plan key `wide`'),
        Code('span', OBSERVED, 'bound: a plan key `span`'),
    )),
)


def entries() -> tuple[Row, ...]:
    """S2's spine plus the vocabulary the tree grew after it: the whole register.

    Imported here, not at the top, because the triage imports `Code`, `Row` and the kind
    constants from this module: the model must exist before a row can be written, and the rows
    are the only thing that needs it.
    """
    from app.composition.intent.vocabulary_growth import GROWTH

    return SPINE + GROWTH


def spellings() -> frozenset[str]:
    """Every code string the register holds, in every scope and class."""
    return frozenset(code.code for row in entries() for code in row.codes)


def classed(*kinds: str) -> tuple[Code, ...]:
    """Every spelling in any of these classes."""
    return tuple(code for row in entries() for code in row.codes if code.kind in kinds)


def emitterless(source: str) -> tuple[str, ...]:
    """The `missing` codes no module names: a claim about a check nobody wrote.

    A `missing` row states that the code is implemented and only its counterexample is absent. If
    no module outside this register names the code, the second half is false and the row is worse
    than an untested guard: the next person trusts it. Three such rows were found by hand
    (`plate.lead-image`, `plate.no-image`, `plate.already-in-body`), and a fourth
    (`picture/fetch-failed`) is unbuilt on purpose — Q82 §5 keeps it `missing` until the drawing
    path fetches. This is the mechanical form of that search, so the list cannot rot.

    **An emitter is necessary and not sufficient.** `page.unbalanced` passed this sweep — the
    string is in `contract.py` — and could never fire, because its guard compared
    `page_box.content_w` with `page_box.text_w` and the engine's only two page boxes have them
    equal (657.6 each, 358 each). So a `missing` row owes two answers, not one: *is there an
    emitter* (this function) **and** *can a fixture make it true* (a counterexample, which is what
    the witness names). The second has no mechanical check yet; where it is known to fail, the
    row's witness says so. `TASK-DK0328` answered it for `page.unbalanced` — the guard measures
    the drawn width now and the row is `exercised` — and that is what moving a row out of
    `missing` means: the counterexample exists, not just the string.

    `source` is every module outside `vocabulary*.py`, joined: passing it in is what lets a test
    delete one emitter and ask this question again.
    """
    found: list[str] = []
    for code in classed(MISSING):
        if code.code in source:
            continue
        # A ledger code is spelled by its scope: `f"{scope}.text-missing"` is both spellings.
        suffix = code.code[len("ledger.drawn.") :] if code.code.startswith("ledger.drawn.") else ""
        if not suffix and code.code.startswith("ledger."):
            suffix = code.code[len("ledger.") :]
        if suffix and "{scope}." + suffix in source:
            continue
        found.append(code.code)
    return tuple(found)


def consumer_of(code: str) -> tuple[str, str]:
    """(family, consumer) for one spelling: who reads it, or what it protects."""
    for row in entries():
        if any(entry.code == code for entry in row.codes):
            return row.family, FAMILY_CONSUMER[row.family]
    return "", ""
