"""The register: every element S2 decided, one row each, with the evidence it cited.

`docs/studies/s2-vocabulary.md` judged 139 elements across twelve families and wrote `kept` /
`amended` / `dropped` / `proposal` against each one. That judgement lived only in prose.
`segments.BOUNDARY_CODES` and `segments.EXCLUSION_CODES` promised that a code outside them was a
test failure, and no test read either tuple, so two emitted codes stayed undeclared for a slice.

This module is the same judgement as data, so one test can hold the code to it
(`backend/tests/test_composition_vocabulary.py`). It is a transcription, not an audit: the class
and the evidence are S2's. A row that disagrees with the study is a defect here, not a re-reading,
and listing a proposal decides nothing.

A row's `codes` are the spellings the element has in the engine. Most carry one; an element S2
spells once per scope (the ledger's suffixes) or once per class (`page.thin`) carries all of them,
and the page-level copies of the plan's verdict carry `page.devices` / `page.structure` so that
drop can be checked. An element with no spelling at all (`cue-suppression`) carries its name, so
the decision still has a key. `proved_by` is S2's own citation with the markdown removed: a test
name, a count, a captured page, or an em dash where S2 marked the row `[unproved]`.

Nothing here reads the emitters. The test does, and that is the point: this file says what S2
decided, the test asks whether the code still agrees.
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import Final

#: S2's four classes, spelled as the study spells them. The two qualifiers are part of the class:
#: "a falsifier exists and no page has met it" is a different claim from "it fires on real
#: material and no test names it", and a register that merged them would hide which is which.
KEPT: Final[str] = "kept"
KEPT_TEST: Final[str] = "kept (test only)"
KEPT_MEASURED: Final[str] = "kept (measured only)"
AMENDED: Final[str] = "amended"
DROPPED: Final[str] = "dropped"
PROPOSAL: Final[str] = "proposal"

#: S2's three evidence kinds, and the mark for having none of them.
TEST: Final[str] = "test"
MEASURED: Final[str] = "measured"
RENDERED: Final[str] = "rendered"
UNPROVED: Final[str] = "unproved"


@dataclass(frozen=True)
class Row:
    """One element, as S2 decided it. `codes` is what an emitter would spell."""

    family: str
    codes: tuple[str, ...]
    klass: str
    evidence: tuple[str, ...]
    proved_by: str


#: The study, in its own order. One row per table line; a line whose element has several
#: spellings keeps them together, because S2 decided the element once.
ENTRIES: Final[tuple[Row, ...]] = (
    # A · segment kinds
    Row("A", ('lede',), KEPT, (TEST, MEASURED, RENDERED),
        'test_boundaries_come_from_the_payloads_own_structure · lead.most-paragraphs 8/8 '
        'records · long-read A4 p1'),
    Row("A", ('section',), KEPT, (TEST, MEASURED, RENDERED),
        'same test · boundary.section 57 · long-read A4 p7'),
    Row("A", ('sponsor',), KEPT, (TEST, MEASURED, RENDERED),
        'test_sponsor_copy_is_excluded_with_a_reason_and_nothing_else_is · '
        'boundary.sponsor 18, excluded.sponsor + exclude.sponsor-copy on long-read and '
        'image-heavy · long-read A4 p1 (block 0 absent, plate at block 1)'),
    Row("A", ('closing',), KEPT, (TEST, MEASURED),
        'test_the_closing_vocabulary_matches_the_prototype_it_replaces · boundary.closing '
        '6, boundary.closing-link-line 6, running head "closing matter" on long-read A4 '
        'p10 and image-heavy A4 p8 (neither page captured)'),
    Row("A", ('other',), PROPOSAL, (UNPROVED,), '—'),

    # B · boundary codes
    Row("B", ('boundary.lede-start',), KEPT, (TEST, MEASURED),
        'test_boundaries_come_from_the_payloads_own_structure · 101'),
    Row("B", ('boundary.section',), KEPT, (TEST, MEASURED), 'same · 57'),
    Row("B", ('boundary.sponsor',), KEPT, (TEST, MEASURED), '2 tests · 18'),
    Row("B", ('boundary.item-title',), KEPT_TEST, (TEST,), 'same test, on the fixture'),
    Row("B", ('boundary.closing',), KEPT, (TEST, MEASURED), '6 (long-read)'),
    Row("B", ('boundary.closing-link-line',), KEPT_MEASURED, (MEASURED,), '6 (image-heavy)'),
    Row("B", ('boundary.sponsor-end',), PROPOSAL, (UNPROVED,), '—'),
    Row("B", ('boundary.unresolved',), KEPT, (TEST, MEASURED, RENDERED),
        'test_a_boundary_the_rules_cannot_establish_is_reported_not_invented · 8 (2 per '
        'shape on long-read and image-heavy) · long-read A4 p6 (data-unresolved in the '
        'drawer)'),
    Row("B", ('boundary.divider',), KEPT_TEST, (TEST,),
        'test_a_wide_repeat_between_text_runs_is_a_divider'),
    Row("B", ('boundary.duplicate-figure',), AMENDED, (MEASURED,),
        '8 (the evidence half of excluded.duplicate-figure)'),
    Row("B", ('boundary.held',), PROPOSAL, (UNPROVED,), '—'),

    # C · exclusion codes
    Row("C", ('excluded.sponsor',), KEPT, (TEST, MEASURED),
        'test_sponsor_and_start · 8 (block 0 on long-read and image-heavy, both shapes)'),
    Row("C", ('exclude.sponsor-copy',), AMENDED, (TEST, MEASURED),
        'test_sponsor_copy_is_excluded_with_a_reason_and_nothing_else_is · 4 (long-read '
        'blocks 25-34)'),
    Row("C", ('excluded.divider',), KEPT_TEST, (TEST,), 'test_a_genuine_divider_is_still_excluded'),
    Row("C", ('excluded.duplicate-figure',), KEPT_MEASURED, (MEASURED,),
        '2 real exclusions: long-read block 63, image-heavy block 64'),
    Row("C", ('segment.held',), KEPT_TEST, (TEST,),
        'test_a_thin_furniture_page_is_recorded_not_silently_dropped'),

    # D · break reasons
    Row("D", ('break.capacity',), KEPT, (TEST, MEASURED),
        'test_the_break_carries_its_reason_and_the_numbers_that_caused_it · 51'),
    Row("D", ('break.widow',), KEPT, (TEST, MEASURED),
        'test_a_two_line_widow_is_pushed_to_the_next_continuation_page · 1 (image-heavy '
        'phone)'),
    Row("D", ('break.stranded-heading',), KEPT, (TEST, MEASURED),
        'test_a_heading_is_not_left_at_the_foot_of_a_page · 3'),
    Row("D", ('break.single-block',), KEPT_TEST, (TEST,),
        'test_a_block_taller_than_a_page_is_placed_alone_and_recorded'),
    Row("D", ('break.source-exhausted',), KEPT_MEASURED, (MEASURED,),
        '8 (the last content page of every record)'),
    Row("D", ('break.segment-start',), KEPT_MEASURED, (MEASURED,),
        '3 (a page that opens a new piece)'),
    Row("D", ('break.picture-deferred',), KEPT, (TEST, MEASURED),
        'test_a_picture_that_does_not_fit_defers_and_the_page_ends_at_the_gap · 6'),
    Row("D", ('break.heading-alone',), KEPT_TEST, (TEST,),
        'test_a_heading_that_cannot_fit_beside_its_block_still_finishes'),
    Row("D", ('break.orphan-opener',), KEPT_TEST, (TEST,),
        'test_a_lead_in_mark_moves_down_with_the_material_it_introduces'),
    Row("D", ('break.folded',), PROPOSAL, (UNPROVED,), '—'),
    Row("D", ('break.balanced',), PROPOSAL, (UNPROVED,), '—'),
    Row("D", ('break.block-too-tall',), PROPOSAL, (UNPROVED,), '—'),

    # E · pagination findings
    Row("E", ('pagination.block-overflows',), KEPT_TEST, (TEST,), '5 tests'),
    Row("E", ('pagination.picture-deferred',), KEPT, (TEST, MEASURED),
        "6 tests · 8 (6 of them are also the page's break reason)"),
    Row("E", ('pagination.picture-shrunk',), KEPT, (TEST, MEASURED), '3 tests · 5'),
    Row("E", ('pagination.picture-below-floor',), KEPT, (TEST, MEASURED),
        'test_a_picture_shorter_than_the_floor_at_full_width_prints_whole · 19'),
    Row("E", ('pagination.front-short',), KEPT, (TEST, MEASURED),
        '5 tests · 5 in the contracts (long-read A4 6/8 lines, image-heavy A4 4/8 and '
        'phone 5/8, sparse 6/8 both shapes)'),
    Row("E", ('pagination.short-page',), KEPT_TEST, (TEST,),
        'test_a_page_that_would_hold_one_short_line_is_rebalanced'),
    Row("E", ('pagination.budget-exhausted',), KEPT_TEST, (TEST,),
        'test_pagination_refuses_rather_than_looping_when_it_cannot_advance'),
    Row("E", ('pagination.no-progress',), KEPT_TEST, (TEST,), '3 tests'),
    Row("E", ('pagination.heading-orphaned',), KEPT_TEST, (TEST,), '2 tests'),
    Row("E", ('pagination.picture-box-mismatch',), KEPT_TEST, (TEST,),
        'test_a_rendered_picture_box_that_differs_from_the_plan_is_a_finding'),
    Row("E", ('pagination.short-column',), DROPPED, (UNPROVED,),
        'declared in report.RECORDED_CODES, emitted by nothing'),
    Row("E", ('pagination.image-shrunk',), DROPPED, (UNPROVED,),
        'named in slice-s1.md § Fallbacks, exists in no emitter'),
    Row("E", ('pagination.page-overflows',), DROPPED, (UNPROVED,),
        'named in slice-s1.md § Fallbacks, exists in no emitter'),

    # F · page findings
    Row("F", ('page.thin.accidental', 'page.thin.by-design'), KEPT, (TEST, MEASURED),
        'test_a_thin_furniture_page_is_recorded_not_silently_dropped · 2 (long-read A4 '
        'p10 at 15.2% of capacity, phone p15 at 21.8%)'),
    Row("F", ('page.folded',), KEPT_TEST, (TEST,),
        'test_a_one_line_page_folds_into_the_previous_page'),
    Row("F", ('page.unbalanced',), AMENDED, (UNPROVED,),
        '0 occurrences, no test; its why reads "nothing is designed for the rest" while '
        'the plan separately writes remainder_use'),
    Row("F", ('page.orphan-opener',), KEPT_TEST, (TEST,), '2 tests'),
    Row("F", ('page.over-box',), KEPT_TEST, (TEST,),
        'test_a_page_rendered_taller_than_its_box_is_a_finding'),
    Row("F", ('page.furniture-mismatch',), KEPT_TEST, (TEST,),
        'test_a_short_furniture_reserve_is_a_finding'),
    Row("F", ('page.furniture-reserve-long',), KEPT, (TEST, MEASURED),
        'test_a_reserve_longer_than_one_snapshot_prints_is_recorded_not_fatal · 13 '
        'notices across 8 records'),
    Row("F", ('page.jump-missing',), KEPT_TEST, (TEST,),
        'test_a_page_that_ends_mid_story_prints_its_cue_and_the_snapshot_says_so'),
    Row("F", ('page.jump-mismatch',), PROPOSAL, (UNPROVED,), '—'),
    Row("F", ('page.close',), KEPT_MEASURED, (MEASURED,), '6 (every multi-page episode)'),
    Row("F", ('page.opening',), DROPPED, (UNPROVED,),
        "still shown in the study's sample contract; no emitter"),

    # G · identity, orientation and cues
    Row("G", ('identity.mixed',), KEPT, (TEST, MEASURED),
        '2 tests · 4 (long-read A4 p6, p8; phone 2)'),
    Row("G", ('opener.repeated',), KEPT_MEASURED, (MEASURED, RENDERED),
        '2 (long-read A4/phone p6: block 34 "Following" collapses into "The OpenAI Saudi '
        'spy caper") · long-read A4 p7'),
    Row("G", ('deck.repeated-in-note',), KEPT, (TEST, MEASURED),
        '2 tests · 4 (image-heavy, sparse)'),
    Row("G", ('ledger.identity',), KEPT_TEST, (TEST,),
        'test_the_ledger_refuses_a_running_title_that_is_not_the_first_blocks'),
    Row("G", ('running_title',), KEPT, (TEST, MEASURED, RENDERED),
        'test_a_page_is_named_by_the_material_its_first_body_block_belongs_to · every '
        'page · long-read A4 p1/p6/p7'),
    Row("G", ('jump_in',), KEPT, (TEST, RENDERED),
        'test_a_continuation_cue_names_a_page_that_continues_the_named_story · long-read '
        'A4 p6 "continued from A5"'),
    Row("G", ('jump_out',), KEPT, (TEST, RENDERED), 'same · long-read A4 p1 "Continued on A2"'),
    Row("G", ('cue-suppression',), AMENDED, (TEST, RENDERED),
        'test_a_piece_that_already_printed_its_opener_prints_no_second_head, '
        'test_only_the_page_states_a_cue_so_a_reader_actually_meets_it · long-read A4 p6 '
        'has no out-cue though material follows'),
    Row("G", ('page.section',), KEPT_MEASURED, (RENDERED,),
        'long-read A4 p1/p6 prints the source name "Platformer"'),
    Row("G", ('note', 'drop_cap_block', 'is_stub'), KEPT, (TEST, MEASURED),
        'test_the_disclosure_prints_as_a_note_and_the_body_starts_after_it, '
        'test_a_stub_alone_does_not_count_as_the_front_start · long-read A4 p1 notes [2, '
        '3], drop cap block 4'),
    Row("G", ('plate_block',), KEPT, (TEST, RENDERED),
        'test_the_plate_is_never_the_excluded_metadata_image · long-read A4 p1'),
    Row("G", ('identity',), AMENDED, (TEST, MEASURED),
        'test_a_mixed_page_names_both_pieces_of_material_and_opens_the_second · 3 pieces '
        'on long-read A4 p6'),
    Row("G", ('identity_block',), KEPT, (TEST, MEASURED, RENDERED),
        'test_a_page_that_opens_with_a_divider_is_named_for_the_text_after_it, '
        'test_no_page_is_named_for_a_picture · long-read A4 p6 block 22, p7 block 40 · '
        'p6/p7'),
    Row("G", ('LABELS', 'own_title'), KEPT_MEASURED, (MEASURED,),
        '2 (image-heavy A4 p8 running head "closing matter")'),
    Row("G", ('remainder_use',), AMENDED, (UNPROVED,), '—'),
    Row("G", ('page.devices', 'page.structure'), DROPPED, (MEASURED,),
        'every page carries them; their only reader is the surface\'s "why this page" '
        'drawer (scripts/slice/surface/slice.js:175)'),

    # H · devices and their parameters
    Row("H", ('figure.number-with-context',), KEPT, (TEST, MEASURED),
        'test_a_quantity_with_context_is_printed_with_its_clause · 5 (42 states, 12.6 '
        'percent, 128 minutes)'),
    Row("H", ('figure.withheld',), KEPT_TEST, (TEST,), '3 tests'),
    Row("H", ('figure.no-number-in-source',), KEPT, (TEST, MEASURED),
        'test_a_sparse_item_withholds_the_gestures_instead_of_inventing_them · 2 (sparse)'),
    Row("H", ('quote.verbatim-sentence',), KEPT_MEASURED, (MEASURED,), '5'),
    Row("H", ('quote.no-verbatim-sentence',), KEPT_TEST, (TEST,),
        'test_a_lead_without_a_quotable_sentence_withholds_the_quote'),
    Row("H", ('plate.lead-image',), KEPT_MEASURED, (MEASURED,), '4'),
    Row("H", ('plate.no-image',), KEPT_MEASURED, (MEASURED,), '2 (sparse)'),
    Row("H", ('plate.already-in-body',), KEPT_MEASURED, (MEASURED,), '2 (synthetic)'),
    Row("H", ('device.withheld-for-space',), KEPT_MEASURED, (MEASURED,),
        '8 (image-heavy both shapes, long-read phone, synthetic phone)'),
    Row("H", ('continuation.capacity-break',), AMENDED, (MEASURED,), '6'),
    Row("H", ('continuation.not-enough-substance',), AMENDED, (TEST, MEASURED),
        'test_a_sparse_item_withholds_the_gestures_instead_of_inventing_them · 2 (sparse)'),

    # I · ledger findings
    Row("I", ('ledger.count', 'ledger.drawn.count'), KEPT_TEST, (TEST,),
        'test_a_plan_that_declares_coverage_and_emits_nothing_is_a_finding'),
    Row("I", ('ledger.extra', 'ledger.drawn.extra'), KEPT_TEST, (TEST,), '—'),
    Row("I", ('ledger.missing', 'ledger.drawn.missing'), KEPT_TEST, (TEST,), '—'),
    Row("I", ('ledger.order', 'ledger.drawn.order'), KEPT_TEST, (TEST,),
        'test_the_ledger_names_a_page_whose_picture_is_drawn_behind_the_next_paragraph'),
    Row("I", ('ledger.order-across-pages', 'ledger.drawn.order-across-pages'), KEPT_TEST, (TEST,),
        'test_a_jump_is_named_at_the_first_and_the_last_page_pair'),
    Row("I", ('ledger.text-missing', 'ledger.drawn.text-missing'), KEPT_TEST, (TEST,),
        'test_an_emptied_paragraph_is_a_finding'),
    Row("I", ('ledger.text-truncated', 'ledger.drawn.text-truncated'), KEPT_TEST, (TEST,),
        'test_no_drawn_paragraph_is_a_fragment_of_its_source_block'),
    Row("I", ('ledger.text-mismatch', 'ledger.drawn.text-mismatch'), KEPT_TEST, (TEST,),
        'test_a_paragraph_replaced_by_a_sentence_is_a_finding'),
    Row("I", ('ledger.picture-missing', 'ledger.drawn.picture-missing'), KEPT_TEST, (TEST,),
        'test_a_removed_picture_is_a_finding'),
    Row(
        'I',
        ('ledger.picture-url-mismatch', 'ledger.drawn.picture-src-mismatch'),
        KEPT_TEST,
        (TEST,),
        'test_a_changed_image_url_in_the_plan_is_a_finding, '
        'test_a_changed_image_src_in_the_dom_is_a_finding',
    ),
    Row("I", ('ledger.duplicated', 'ledger.drawn.duplicated'), PROPOSAL, (UNPROVED,), '—'),
    Row("I", ('ledger.items-missing', 'ledger.drawn.items-missing'), PROPOSAL, (UNPROVED,), '—'),
    Row("I", ('ledger.items-mismatch', 'ledger.drawn.items-mismatch'), PROPOSAL, (UNPROVED,), '—'),
    Row("I", ('ledger.picture-extra', 'ledger.drawn.picture-extra'), PROPOSAL, (UNPROVED,), '—'),
    Row(
        'I',
        ('ledger.picture-duplicated', 'ledger.drawn.picture-duplicated'),
        PROPOSAL,
        (UNPROVED,),
        '—',
    ),
    Row(
        'I',
        ('ledger.picture-identity-unstated', 'ledger.drawn.picture-identity-unstated'),
        PROPOSAL,
        (UNPROVED,),
        '—',
    ),
    Row(
        'I',
        ('ledger.repeat-not-in-source', 'ledger.drawn.repeat-not-in-source'),
        KEPT_TEST,
        (TEST,),
        '4 tests incl. test_an_invented_quote_is_a_finding',
    ),
    Row("I", ('ledger.repeat-unlabelled', 'ledger.drawn.repeat-unlabelled'), KEPT_TEST, (TEST,),
        'test_the_drawn_quote_must_match_the_source_and_carry_its_label'),
    Row("I", ('ledger.repeat-missing', 'ledger.drawn.repeat-missing'), PROPOSAL, (UNPROVED,), '—'),
    Row("I", ('ledger.omission-unstated', 'ledger.drawn.omission-unstated'), PROPOSAL, (UNPROVED,),
        '—'),
    Row("I", ('ledger.unsupported-kind', 'ledger.drawn.unsupported-kind'), KEPT_TEST, (TEST,),
        'test_an_unknown_block_kind_is_a_finding_not_silence'),
    Row("I", ('ledger.identity', 'ledger.drawn.identity'), KEPT_TEST, (TEST,),
        'test_the_ledger_refuses_a_running_title_that_is_not_the_first_blocks'),
    Row("I", ('missing-binding', 'stale-plan', 'stale-surface'), KEPT, (TEST,),
        'test_a_dom_snapshot_is_bound_to_its_plan_and_renderer, '
        'test_a_snapshot_that_cannot_be_trusted_is_reported_not_reconciled_to_zero'),

    # J · held, close, lead and constraints
    Row("J", ('held.not-in-this-slice',), AMENDED, (TEST, MEASURED),
        'test_a_held_item_is_a_justified_omission_with_a_reason · 16 (3 long-read, 4 '
        'image-heavy, 1 synthetic)'),
    Row("J", ('held.omitted-for-space',), PROPOSAL, (UNPROVED,), '—'),
    Row("J", ('close.spent',), KEPT, (TEST, MEASURED),
        'test_a_multi_page_close_carries_something_and_says_what · 6'),
    Row("J", ('close.folded',), KEPT, (TEST, MEASURED),
        'test_a_one_page_edition_has_no_close_page · 2 (sparse)'),
    Row("J", ('lead.most-paragraphs',), KEPT_MEASURED, (MEASURED,),
        '8/8, with params.order, paragraphs, of_items'),
    Row("J", ('text.verbatim',), AMENDED, (TEST,),
        'test_invented_text_is_a_violation_not_a_display'),
    Row("J", ('body.once',), AMENDED, (TEST,),
        'test_two_occurrences_of_one_url_are_two_pictures_both_accounted'),
    Row("J", ('range.kept',), KEPT, (TEST,), 'test_every_displayed_range_maps_to_the_frozen_input'),
    Row("J", ('context.preserved',), AMENDED, (TEST,),
        'test_a_quantity_with_context_is_printed_with_its_clause'),

    # K · evidence-binding states
    Row("K", ('current',), KEPT, (TEST, MEASURED),
        'test_a_capture_under_the_current_plan_and_surface_is_current · 8 records'),
    Row("K", ('not-captured',), KEPT, (TEST, MEASURED),
        'test_a_page_nobody_captured_is_counted_and_not_an_error · 6 captured of 78 pages'),
    Row("K", ('unbound',), KEPT, (TEST,), '3 tests'),
    Row("K", ('stale-plan',), KEPT, (TEST,),
        'test_a_changed_plan_invalidates_every_record_that_used_it'),
    Row("K", ('stale-surface',), KEPT, (TEST,),
        'test_a_changed_surface_invalidates_the_record_too'),
    Row("K", ('stale-pages',), KEPT, (TEST,), 'test_a_page_count_mismatch_is_stale'),
    Row("K", ('stale-sidecar',), KEPT, (TEST,), '4 tests'),
    Row("K", ('chrome-mismatch',), KEPT, (TEST, MEASURED),
        'test_a_short_furniture_reserve_is_a_finding (through the finding) · 0'),

    # L · the plan schema, beyond geometry
    Row("L", ('schema', 'title', 'label', 'renderer'), KEPT, (TEST,),
        'test_the_geometry_is_one_home_and_the_plan_carries_it asserts renderer.kind'),
    Row("L", ('lead',), KEPT, (TEST, MEASURED), '8/8'),
    Row("L", ('devices', 'structure'), KEPT, (TEST, MEASURED),
        'test_every_device_used_or_withheld_carries_a_structured_reason · every record'),
    Row("L", ('constraints',), AMENDED, (TEST,), 'none names them'),
    Row("L", ('held', 'held_omitted'), KEPT, (TEST,),
        'test_a_held_item_without_a_destination_prints_no_link'),
    Row("L", ('segments',), KEPT, (TEST,), 'test_boundaries_come_from_the_payloads_own_structure'),
    Row("L", ('unresolved',), AMENDED, (TEST, MEASURED),
        'test_an_unresolved_boundary_reaches_the_page_that_carries_it · 2 per '
        'long-read/image-heavy shape'),
    Row("L", ('exclusions',), KEPT, (TEST,),
        'test_sponsor_copy_is_excluded_with_a_reason_and_nothing_else_is'),
    Row("L", ('accounting',), AMENDED, (TEST,),
        'test_printed_plus_excluded_equals_source_per_kind — which the real artifacts '
        'fail'),
    Row("L", ('pagination',), KEPT, (TEST,),
        'test_the_break_carries_its_reason_and_the_numbers_that_caused_it'),
    Row("L", ('pages',), KEPT, (TEST,), 'test_every_displayed_range_maps_to_the_frozen_input'),
    Row(
        'L',
        (
            'reason',
            'ranges',
            'passages',
            'pictures',
            'used_px',
            'fits',
            'shrunk',
            'overflow_px',
        ),
        KEPT,
        (TEST,),
        'test_the_break_carries_its_reason_and_the_numbers_that_caused_it, '
        'test_pages_fit_the_content_box_and_lose_nothing',
    ),
    Row("L", ('counts', 'archive', 'list'), KEPT, (TEST,),
        'test_a_multi_page_close_carries_something_and_says_what'),
    Row("L", ('section_opener',), KEPT, (TEST,),
        'test_a_piece_that_already_printed_its_opener_prints_no_second_head'),
    Row("L", ('regions', 'wide', 'span'), PROPOSAL, (UNPROVED,),
        'as vocabulary — no test reads regions, and the surface reads it for the drawer '
        'only'),
)


def spellings() -> frozenset[str]:
    """Every code string the register holds, in every scope and class."""
    return frozenset(code for row in ENTRIES for code in row.codes)


def classed(*klasses: str) -> tuple[Row, ...]:
    """The rows S2 put in any of these classes. `classed(DROPPED)` is the set to delete."""
    return tuple(row for row in ENTRIES if row.klass in klasses)
