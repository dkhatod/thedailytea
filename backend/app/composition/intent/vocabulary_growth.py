"""The vocabulary the tree grew after S2, and the three things that are not built.

S2 judged the engine as it stood; the surfaces, the cue and continuation checks and the
paragraph split arrived after it. The review of S2 (Q82 §3) asked for these names triaged by
family and consumer rather than counted, so each row carries S2's decision field as `TRIAGE`
and the class the review gave it. `R` holds what does not exist yet, and says so.
"""

from __future__ import annotations

from typing import Final

from app.composition.intent.vocabulary import (
    EXERCISED,
    KEPT,
    MISSING,
    OBSERVED,
    PROPOSAL,
    PROPOSED,
    TRIAGE,
    Code,
    Row,
)

GROWTH: Final[tuple[Row, ...]] = (
    # N · the page that takes the next story's opening (TASK-DK0341): the page that shares its foot,
    # the page that gave it up, and the page that kept its own material instead.
    Row(
        "N",
        TRIAGE,
        (
            Code(
                "page.opening-carried",
                EXERCISED,
                "test_a_page_that_took_the_opening_is_not_a_page_that_refused_one",
            ),
            Code("page.deeper", EXERCISED, "test_a_deeper_page_is_not_a_hole"),
            Code("page.opening-declined", EXERCISED, "test_both_pages_state_the_move"),
            Code("page.opening-handed", EXERCISED, "test_both_pages_state_the_move"),
            Code("page.opening-shared", EXERCISED, "test_both_pages_state_the_move"),
        ),
    ),
    # H · devices the tree grew after S2
    Row.one(
        "H",
        TRIAGE,
        "quote.block-claimed",
        EXERCISED,
        "test_every_candidate_claimed_is_its_own_refusal",
    ),
    # H · a look refused for the material it cannot carry (TASK-DK0234). One
    # spelling for the composer's own `because: "unmet"`, with the fields the
    # look wanted, so a reader's "why" prints a sentence instead of a code.
    Row.one(
        "H",
        TRIAGE,
        "look.unmet",
        EXERCISED,
        "test_a_refused_look_is_frozen_with_the_field_it_lacked",
    ),
    # H · the sequence's two page-level spellings (Q88 §1.4)
    Row.one(
        "H",
        TRIAGE,
        "page.refused",
        EXERCISED,
        "test_a_proposal_the_page_cannot_carry_falls_back_with_its_refusal",
    ),
    # Declared and named by the emitters, emitted by nothing yet: the plan does not print a
    # page's earned role (geometry and the plan are both at budget). Proposed, not kept.
    Row.one("H", TRIAGE, "page.earned", OBSERVED, "bound: a plan key `earned`"),
    # H · a page's repeat whose source the page does not state. A boundary split has to choose
    # the piece that prints it and cannot read the association, so it keeps the repeat on the
    # piece the page begins with and names the state: printing it twice spends the reader's
    # attention and the sheet's height twice, which is what the association exists to stop.
    Row.one(
        "H",
        TRIAGE,
        "device.source-unstated",
        EXERCISED,
        "test_a_page_that_cannot_say_what_its_repeat_repeats_keeps_it_on_the_first_piece",
    ),
    # H · a picture that waits while rows that follow it print (TASK-DK0284). Two rules allow it —
    # the front page keeps the room for the reader's start, and a continued paragraph's second half
    # prints beside its first — and neither may be silent: the record names the picture, the page
    # whose rows passed it, and those rows, so an order inversion is never unexplained.
    Row.one(
        "H",
        TRIAGE,
        "pagination.picture-passed",
        EXERCISED,
        "test_the_front_plate_gives_its_place_to_the_start_and_the_plan_says_so",
    ),
    # J · the edition's page budget (TASK-DK0291), and the range a device may cite. The loop is
    # what changed these witnesses: before it, one item printed and the codes could not fire.
    Row.one(
        "J",
        TRIAGE,
        "edition.under-floor",
        EXERCISED,
        "test_a_thin_day_says_it_is_thin_instead_of_repeating_stories",
    ),
    Row.one(
        "J",
        TRIAGE,
        "range.device-not-in-source",
        EXERCISED,
        "test_a_devices_range_is_inside_its_own_items_body",
    ),
    # J · a story prints whole or it is held (TASK-DK0300). The held record states the pages it
    # needed, the ceiling and what was left, so a story that would have been cut is accounted for.
    Row.one(
        "J",
        TRIAGE,
        "held.needs-block",
        EXERCISED,
        "test_a_story_that_does_not_fit_whole_is_held_with_its_cost",
    ),
    # C · the exclusion record: the platform's own closing furniture (TASK-DK0270). The run is
    # labelled `boundary.closing` and never printed; the reason says which loss it was, so a
    # reader who does not meet "Subscribe now" is owed the record that says why.
    Row.one(
        "C",
        TRIAGE,
        "excluded.closing-furniture",
        EXERCISED,
        "test_long_read_block_6_still_prints_and_block_5_is_named",
    ),
    # C · an advertisement's picture (ADR-0085 amendment 01, TASK-DK0331). Two facts, neither
    # enough alone: the shape is a banner (≥ 6:1) and the position is where an ad sits — over an
    # item's head, or in a sponsor run. **It fires on the paper today**: `long-read` A4 page 9
    # row 0, `{block: 0, aspect: 11.0, at: "item-head"}`. The witness names the control too — a
    # 16:9 plate at the same head must still print, and that is what keeps the shape test honest.
    Row.one(
        "C",
        TRIAGE,
        "excluded.sponsor-banner",
        EXERCISED,
        "test_an_extreme_ratio_at_an_items_head_is_an_excluded_banner "
        "(fires on long-read A4 page 9 row 0; the paired 16:9 control must keep printing)",
    ),
    # D · the page's `reason`, printed in its folio: a page that ends short says why (ADR-0064,
    # TASK-DK0271) — material that did not fit, a picture that deferred, or the story ending.
    Row.one(
        "D",
        TRIAGE,
        "page.short-for-material",
        EXERCISED,
        "test_a_short_page_states_the_material_and_never_hides_a_fit",
    ),
    # D · the four-step order (ADR-0071 amendment 01 §3), one code per step a hole reached: step 4
    # when the material is spent and the page is short on purpose, step 2 when the next story's
    # opening is what the room was for and the page did not take it (TASK-DK0330).
    Row(
        "D",
        TRIAGE,
        (
            Code(
                "page.paced-short",
                EXERCISED,
                "test_a_page_whose_material_is_spent_says_it_is_paced",
            ),
            Code(
                "page.laid-out-short",
                EXERCISED,
                "test_a_hole_the_paginator_made_names_the_break_that_made_it",
            ),
            Code(
                "page.next-story-refused",
                EXERCISED,
                "test_a_hole_that_the_next_story_could_fill_says_what_it_needed",
            ),
        ),
    ),
    # C · the publisher's promotion in a story's opening (TASK-DK0314). The position is the
    # evidence: after the story's first block and before its first section mark, a promotional run
    # is not the story, so the front spends its best position on the story a reader came for. The
    # record names the position and the run, and the blocks stay accounted.
    Row.one(
        "C",
        TRIAGE,
        "excluded.promo-run",
        EXERCISED,
        "test_the_front_opens_with_the_story_not_the_publishers_promos",
    ),
    # C · the opposite observation to the row above: a block a closing run carries that its marker
    # is no evidence about. It prints where it printed, and the record says the rules cannot tell
    # the platform's trailer from the item's text (TASK-DK0270).
    Row.one(
        "C",
        TRIAGE,
        "exclusion.unresolved",
        EXERCISED,
        "test_only_certain_evidence_may_exclude_a_block",
    ),
    # H · the voice a day is set in (TASK-DK0294). The choice names its evidence: how many items
    # the day prints, and the roles the material earns. Two codes for the two directions, because a
    # reader of the record must be able to tell "one subject" from "many sources".
    Row.one(
        "H",
        TRIAGE,
        "stance.many-sources",
        EXERCISED,
        "test_two_materials_reach_two_stances",
    ),
    Row.one(
        "H",
        TRIAGE,
        "stance.one-subject",
        EXERCISED,
        "test_two_materials_reach_two_stances",
    ),
    # H · a day no standing voice can print: the roles are named and so is every voice tried.
    Row.one(
        "H",
        TRIAGE,
        "stance.roles-refused",
        MISSING,
        "counterexample needed: no frozen material earns a role every voice refuses",
    ),
    # M · source fidelity and corruption
    Row(
        "M",
        TRIAGE,
        (
            Code(
                "body.duplicated",
                EXERCISED,
                "test_a_continued_block_is_not_a_duplicate_in_the_contract",
            ),
            Code(
                "body.excluded-and-printed",
                EXERCISED,
                "test_a_block_the_contract_prints_and_excludes_is_a_finding",
            ),
            Code(
                "body.omitted",
                EXERCISED,
                "test_a_block_that_is_neither_printed_nor_excluded_is_a_finding",
            ),
            Code("range.item-not-in-source", MISSING, "counterexample needed"),
            Code("range.length-mismatch", MISSING, "counterexample needed"),
            Code(
                "range.out-of-source",
                EXERCISED,
                "test_a_range_that_runs_past_the_source_is_a_finding",
            ),
            Code(
                "range.picture-count",
                EXERCISED,
                "test_a_block_that_is_neither_printed_nor_excluded_is_a_finding",
            ),
            Code("range.picture-not-in-source", MISSING, "counterexample needed"),
            Code(
                "range.text-not-in-source",
                EXERCISED,
                "test_invented_text_is_a_violation_not_a_display",
            ),
            Code(
                "ledger.continued-cut",
                EXERCISED,
                "test_a_plan_continuation_cut_is_a_finding",
            ),
            Code(
                "ledger.continued-interrupted",
                EXERCISED,
                "test_a_block_between_two_halves_of_one_paragraph_is_refused",
            ),
            Code(
                "ledger.drawn.continued-cut", MISSING, "test_a_drawn_continuation_cut_is_a_finding"
            ),
            Code(
                "ledger.drawn.continued-interrupted",
                EXERCISED,
                "test_a_block_between_two_halves_of_one_paragraph_is_refused",
            ),
            Code(
                "ledger.drawn.repeat-extra",
                MISSING,
                "test_a_drawn_repeat_the_plan_does_not_claim_is_a_finding",
            ),
            Code(
                "ledger.drawn.repeat-mismatch",
                EXERCISED,
                "test_the_drawn_quote_must_match_the_source_and_carry_its_label",
            ),
            Code(
                "ledger.drawn.repeat-value-mismatch",
                EXERCISED,
                "test_a_drawn_repeat_value_that_differs_is_a_finding",
            ),
            Code(
                "ledger.drawn.split-mismatch",
                EXERCISED,
                "test_a_half_that_normalises_the_source_is_refused",
            ),
            Code(
                "ledger.drawn.split-offset-unstated",
                EXERCISED,
                "test_a_half_that_does_not_say_where_it_was_cut_is_refused",
            ),
            Code(
                "ledger.drawn.split-unit-boundary",
                EXERCISED,
                "test_a_cut_inside_a_surrogate_pair_is_refused_by_name",
            ),
        ),
    ),
    # N · rendered-page integrity
    Row(
        "N",
        TRIAGE,
        (
            Code(
                "paragraph.continued",
                EXERCISED,
                "test_a_continuation_record_whose_pages_lag_the_split_states_the_cue_where_the_block_prints",
            ),
            Code(
                "break.paragraph-continued",
                EXERCISED,
                "test_a_paragraph_that_does_not_fit_continues_with_a_record",
            ),
            Code(
                "page.continuation-capped",
                EXERCISED,
                "test_the_second_half_opens_flush_and_without_a_cap",
            ),
            Code(
                "page.continuation-gap",
                EXERCISED,
                "test_a_continuation_with_a_page_between_its_halves_is_refused",
            ),
            Code(
                "page.continuation-indented",
                EXERCISED,
                "test_the_second_half_opens_flush_and_without_a_cap",
            ),
            Code(
                "page.continuation-missing",
                EXERCISED,
                "test_a_plan_piece_the_page_never_printed_is_a_finding",
            ),
            Code(
                "page.continuation-too-short",
                EXERCISED,
                "test_a_one_line_half_is_refused_on_either_side",
            ),
            Code(
                "page.continuation-unrecorded",
                EXERCISED,
                "test_a_piece_the_plan_never_declared_is_a_finding",
            ),
            Code(
                "page.cue-destination-mismatch",
                EXERCISED,
                "test_the_cue_check_resolves_its_label_on_the_destination_page",
            ),
            Code(
                "page.cue-destination-missing",
                EXERCISED,
                "test_a_cue_with_no_destination_page_is_a_finding",
            ),
            Code(
                "page.cue-destination-unmeasured",
                EXERCISED,
                "test_the_cue_check_resolves_its_label_on_the_destination_page",
            ),
            Code(
                "page.cue-misplaced",
                EXERCISED,
                "test_the_incoming_cue_prints_above_the_first_body_block",
            ),
            Code(
                "page.cue-target-mismatch",
                EXERCISED,
                "test_the_out_cue_states_the_block_that_continues_and_the_check_reads_it",
            ),
            Code(
                "page.cue-target-missing",
                EXERCISED,
                "test_the_out_cue_states_the_block_that_continues_and_the_check_reads_it",
            ),
            Code(
                "page.cue-target-unstated",
                EXERCISED,
                "test_the_out_cue_states_the_block_that_continues_and_the_check_reads_it",
            ),
            Code(
                "page.cue-unmeasured",
                EXERCISED,
                "test_the_incoming_cue_prints_above_the_first_body_block",
            ),
        ),
    ),
    # O · page and folio invariants
    Row(
        "O",
        TRIAGE,
        (
            Code(
                "page.empty", EXERCISED, "test_a_held_list_page_survives_and_names_every_held_story"
            ),
            Code("page.jump-in-missing", MISSING, "counterexample needed"),
        ),
    ),
    # P · repeat and divider accounting
    Row(
        "P",
        TRIAGE,
        (
            Code(
                "picture.repeat",
                EXERCISED,
                "test_a_picture_that_already_printed_is_a_repeat_exclusion_not_a_second_print; "
                "suppressed as a repeat with first_printed_at_block, never as a divider",
            ),
            Code(
                "picture.identity-uncertain",
                EXERCISED,
                "test_a_hostless_url_is_not_an_identity_so_the_repeat_prints_and_is_counted",
            ),
            Code(
                "separator.divider",
                EXERCISED,
                "test_a_named_divider_is_deleted_wherever_it_appears_and_never_reports_a_shape; "
                "alt, role or asset name decides, and an unnamed wide picture prints",
            ),
            Code(
                "excluded.sponsor-repeat",
                EXERCISED,
                "test_a_sponsor_asset_inside_a_paid_run_is_evidence_too",
            ),
        ),
    ),
    # Q · fit, deferral and the retry a fetch failure needs
    Row(
        "Q",
        TRIAGE,
        (
            Code("picture.deferred", MISSING, "counterexample needed"),
            Code("picture.fits", MISSING, "counterexample needed"),
            Code("picture.short-at-full-width", MISSING, "counterexample needed"),
            Code("picture.shrunk-to-room", MISSING, "counterexample needed"),
            Code(
                "picture/fetch-failed",
                MISSING,
                "counterexample: a 404 on a picture URL keeps the source occurrence and records "
                "a retryable rendering failure with its status (Q82 5)",
                emitter=False,
            ),
        ),
    ),
    # N · a credit the source never stated (TASK-DK0321). One author per name: the DK0321 owner
    # registered this code, and a duplicate spelling fails the register's own rule.
    Row.one(
        "N",
        KEPT,
        "credit.shape-only",
        EXERCISED,
        "test_a_shape_only_credit_is_recorded_as_unverified_and_still_moves_the_opener "
        "(no parser writes a caption field today, so only a fixture makes it fire)",
    ),
    Row.one(
        "N",
        KEPT,
        "credit.separated",
        EXERCISED,
        "test_a_credit_whose_picture_is_on_another_page_is_recorded_with_both_pages "
        "(a page break between a picture and its credit; no parser field states the link, and "
        "no plan on disk separates one today — the phone plan does not print those credits)",
    ),
    # R · a number is data
    Row.one("R", PROPOSAL, "stance-field", PROPOSED, "not implemented: a number is data"),
    # R · the archetypes (ADR-0072 §4)
    Row.one(
        "R", PROPOSAL, "archetype-pass", PROPOSED, "not implemented: the archetypes (ADR-0072 §4)"
    ),
    # R · the banker and the sequence pass
    Row.one(
        "R", PROPOSAL, "banker-pass", PROPOSED, "not implemented: the banker and the sequence pass"
    ),
)
