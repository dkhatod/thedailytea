# S2 · the vocabulary, decided from what the slice proved

**Scope:** the composition engine's named vocabulary — segment kinds, boundary codes, exclusion
codes, break reasons, pagination and page findings, identity and cue codes, devices and their
parameters, the ledger's reasons, and the non-geometry fields of the plan schema.

**Question:** for each element, does it stay, in what amended form, or does it go?

**Rule:** an element stays only when the slice produced evidence for it. Evidence is one of three
things, and nothing else:

| mark | means | where it lives |
|---|---|---|
| `[test]` | a named test fails without it | `backend/tests/test_composition_*.py`, named per row |
| `[measured]` | the element occurs in a bound artifact, with a count | `harness-local/slice/out/<snapshot>/plan-*.json`, `contract-*.json`, `ledger.json`, `manifest.json`, at surface `92b4fedc4036c3e3` |
| `[rendered]` | a reader meets it on a captured page | `harness-local/slice/shots/s1e-long-read-{1440-p1,1440-p6,1440-p7,390-p1,390-p8,390-p9}.png`, each bound to this plan and this surface |
| `[unproved]` | none of the above; the code exists and that is all | — |

**Classes:** `kept` · `amended (from X to Y, because Z)` · `dropped` · `proposal` (in the contract,
proved by nothing, or not in the contract at all and needing its own proof). Two qualifiers keep the
`kept` rows honest: `kept (test only)` — a falsifier exists and no page has ever carried it;
`kept (measured only)` — it happens on real material and no test names it, so nothing would notice
if it stopped.

**Method.** I read the emitters, not my memory of them: `segments.py`, `pagination.py`,
`contract.py`, `plan.py`, `ledger.py`, `report.py`, `gate.py`, `terms.py`, `geometry.py`. I then
cross-checked every code string against four artifacts (the four frozen snapshots at two shapes,
plus the tracked `synthetic` fixture) and against the test files, mechanically. Counts below come
from that cross-check, not from parsing by eye.

## The audit in one table

| family | elements | kept | amended | dropped | proposal |
|---|---|---|---|---|---|
| A · segment kinds | 5 | 4 | 0 | 0 | 1 |
| B · boundary codes | 11 | 8 | 1 | 0 | 2 |
| C · exclusion codes | 5 | 4 | 1 | 0 | 0 |
| D · break reasons | 12 | 9 | 0 | 0 | 3 |
| E · pagination findings | 13 | 10 | 0 | 3 | 0 |
| F · page findings | 11 | 8 | 1 | 1 | 1 |
| G · identity, orientation and cues | 16 | 12 | 3 | 1 | 0 |
| H · devices and their parameters | 11 | 9 | 2 | 0 | 0 |
| I · ledger findings (23 rows, both scopes) | 23 | 15 | 0 | 0 | 8 |
| J · held, close, lead, constraints | 9 | 4 | 4 | 0 | 1 |
| K · evidence-binding states | 8 | 8 | 0 | 0 | 0 |
| L · plan schema, not geometry | 15 | 11 | 3 | 0 | 1 |
| **total** | **139** | **102** | **15** | **5** | **17** |

Four of the five drops are codes that exist nowhere but a study or a declaration: they are prose
that outlived its emitter. The fifth lives in the emitters (the page-level copies of the plan's
verdict) and is named in § "Dropped or demoted" with the follow-up it needs.

`[measured]` totals for the whole engine, from the bound artifacts: 8 records `current`, 0 stale,
0 over-box, 0 unused page remainder, 0 ledger findings (the counted table in
`slice-s1.md` § "The ledger, counted on four snapshots", backed by 8 bound DOM snapshots), 0
`unresolved` block kinds, 31 pages A4 and
47 pages phone across the four snapshots, 6 pages captured of 78. 43 distinct codes appear in the
bound artifacts (four of them are declarations that appear on every record). 27 decision codes
occur on none of the four snapshots.

---

## A · Segment kinds

`segments.KIND_*`; `KINDS` is read by `accounting()`.

| element | evidence | class | note |
|---|---|---|---|
| `lede` | `[test]` `test_boundaries_come_from_the_payloads_own_structure` · `[measured]` `lead.most-paragraphs` 8/8 records · `[rendered]` long-read A4 p1 | kept | the lead is one segment, always present |
| `section` | `[test]` same test · `[measured]` `boundary.section` 57 · `[rendered]` long-read A4 p7 | kept | |
| `sponsor` | `[test]` `test_sponsor_copy_is_excluded_with_a_reason_and_nothing_else_is` · `[measured]` `boundary.sponsor` 18, `excluded.sponsor` + `exclude.sponsor-copy` on long-read and image-heavy · `[rendered]` long-read A4 p1 (block 0 absent, plate at block 1) | kept | the sponsor kind is the only kind `EXCLUDED_KINDS` names |
| `closing` | `[test]` `test_the_closing_vocabulary_matches_the_prototype_it_replaces` · `[measured]` `boundary.closing` 6, `boundary.closing-link-line` 6, running head "closing matter" on long-read A4 p10 and image-heavy A4 p8 (neither page captured) | kept | |
| `other` | `[unproved]` | proposal | `accounting.other` is `source: 0` on all eight records: no material has ever produced this kind. Keep the label ("another item"), claim nothing |

## B · Boundary codes

`segments.BOUNDARY_CODES` declares 9. Emitters produce 11.

| element | evidence | class | note |
|---|---|---|---|
| `boundary.lede-start` | `[test]` `test_boundaries_come_from_the_payloads_own_structure` · `[measured]` 101 | kept | |
| `boundary.section` | `[test]` same · `[measured]` 57 | kept | two rules emit it (a heading, a numbered mark) |
| `boundary.sponsor` | `[test]` 2 tests · `[measured]` 18 | kept | |
| `boundary.item-title` | `[test]` same test, on the fixture | kept (test only) | never fired on the four snapshots |
| `boundary.closing` | `[test]` · `[measured]` 6 (long-read) | kept | |
| `boundary.closing-link-line` | `[measured]` 6 (image-heavy) | kept (measured only) | the link-line variant is what image-heavy actually uses |
| `boundary.sponsor-end` | `[unproved]` | proposal | emitted from `_resume`; no test, never fired |
| `boundary.unresolved` | `[test]` `test_a_boundary_the_rules_cannot_establish_is_reported_not_invented` · `[measured]` 8 (2 per shape on long-read and image-heavy) · `[rendered]` long-read A4 p6 (`data-unresolved` in the drawer) | kept | the honest-gap rule; this is the one that keeps the segmenter from inventing a seam |
| `boundary.divider` | `[test]` `test_a_wide_repeat_between_text_runs_is_a_divider` | kept (test only) | never fired: on this material every repeated asset fails the shape or position test |
| `boundary.duplicate-figure` | `[measured]` 8 (the evidence half of `excluded.duplicate-figure`) | amended — from an **undeclared** emitted code to a declared one, because `BOUNDARY_CODES` promises "a code not declared here is a test failure" and this code is emitted 8 times without appearing in the tuple | the promise is false; see Findings 1 |
| `boundary.held` | `[unproved]` | proposal | used only as the evidence of a `segment.held` exclusion, and no exclusion of that kind has ever occurred |

## C · Exclusion codes

| element | evidence | class | note |
|---|---|---|---|
| `excluded.sponsor` | `[test]` `test_sponsor_and_start` · `[measured]` 8 (block 0 on long-read and image-heavy, both shapes) | kept | an anchored ad marker; undeclared in `EXCLUSION_CODES` |
| `exclude.sponsor-copy` | `[test]` `test_sponsor_copy_is_excluded_with_a_reason_and_nothing_else_is` · `[measured]` 4 (long-read blocks 25–34) | amended — from `exclude.sponsor-copy` to `excluded.sponsor-copy`, because one meaning now has two spellings (`excluded.` for the marker, `exclude.` for the run) and they are ordered against each other by a priority dict | the distinction is real (marker vs run); the verb is not |
| `excluded.divider` | `[test]` `test_a_genuine_divider_is_still_excluded` | kept (test only) | never fired on the snapshots |
| `excluded.duplicate-figure` | `[measured]` 2 real exclusions: long-read block 63, image-heavy block 64 | kept (measured only) | **its blocks are missing from `accounting.excluded`** — Findings 3 |
| `segment.held` | `[test]` `test_a_thin_furniture_page_is_recorded_not_silently_dropped` | kept (test only) | never fired |

## D · Break reasons

Twelve codes. Every page carries one; there is no page without a reason.

| element | evidence | class | note |
|---|---|---|---|
| `break.capacity` | `[test]` `test_the_break_carries_its_reason_and_the_numbers_that_caused_it` · `[measured]` 51 | kept | room and need are in `params` |
| `break.widow` | `[test]` `test_a_two_line_widow_is_pushed_to_the_next_continuation_page` · `[measured]` 1 (image-heavy phone) | kept | fires only above `WIDOW_FILL_SHARE` 0.6 |
| `break.stranded-heading` | `[test]` `test_a_heading_is_not_left_at_the_foot_of_a_page` · `[measured]` 3 | kept | class 10 |
| `break.single-block` | `[test]` `test_a_block_taller_than_a_page_is_placed_alone_and_recorded` | kept (test only) | |
| `break.source-exhausted` | `[measured]` 8 (the last content page of every record) | kept (measured only) | no test names it |
| `break.segment-start` | `[measured]` 3 (a page that opens a new piece) | kept (measured only) | no test names it |
| `break.picture-deferred` | `[test]` `test_a_picture_that_does_not_fit_defers_and_the_page_ends_at_the_gap` · `[measured]` 6 | kept | the page's own reason when the deferral is why it ended; 8 deferrals are recorded in all (§ H) |
| `break.heading-alone` | `[test]` `test_a_heading_that_cannot_fit_beside_its_block_still_finishes` | kept (test only) | the last resort when the heading and its block cannot both fit |
| `break.orphan-opener` | `[test]` `test_a_lead_in_mark_moves_down_with_the_material_it_introduces` | kept (test only) | |
| `break.folded` | `[unproved]` | proposal | the fold is tested through `page.folded`; the folded page's own reason is never asserted and no page has folded |
| `break.balanced` | `[unproved]` | proposal | `test_a_page_that_would_hold_one_short_line_is_rebalanced` asserts the behaviour, not this code |
| `break.block-too-tall` | `[unproved]` | proposal | emitted beside `pagination.block-overflows`, which is what the tests read |

## E · Pagination findings

| element | evidence | class | note |
|---|---|---|---|
| `pagination.block-overflows` | `[test]` 5 tests | kept (test only) | never fired on real material |
| `pagination.picture-deferred` | `[test]` 6 tests · `[measured]` 8 (6 of them are also the page's break reason) | kept | |
| `pagination.picture-shrunk` | `[test]` 3 tests · `[measured]` 5 | kept | |
| `pagination.picture-below-floor` | `[test]` `test_a_picture_shorter_than_the_floor_at_full_width_prints_whole` · `[measured]` 19 | kept | a recording, not a failure: a short picture prints whole |
| `pagination.front-short` | `[test]` 5 tests · `[measured]` 5 in the contracts (long-read A4 6/8 lines, image-heavy A4 4/8 and phone 5/8, sparse 6/8 both shapes) | kept | the 8-line target on A4 is still undecided — § "Not decided" |
| `pagination.short-page` | `[test]` `test_a_page_that_would_hold_one_short_line_is_rebalanced` | kept (test only) | |
| `pagination.budget-exhausted` | `[test]` `test_pagination_refuses_rather_than_looping_when_it_cannot_advance` | kept (test only) | the loop-refusal that fixed a 3-second hang |
| `pagination.no-progress` | `[test]` 3 tests | kept (test only) | |
| `pagination.heading-orphaned` | `[test]` 2 tests | kept (test only) | |
| `pagination.picture-box-mismatch` | `[test]` `test_a_rendered_picture_box_that_differs_from_the_plan_is_a_finding` | kept (test only) | |
| `pagination.short-column` | `[unproved]`: declared in `report.RECORDED_CODES`, emitted by nothing | dropped | a code that can never appear is a claim the gate makes about itself |
| `pagination.image-shrunk` | `[unproved]`: named in `slice-s1.md` § Fallbacks, exists in no emitter | dropped | the live code is `pagination.picture-shrunk` |
| `pagination.page-overflows` | `[unproved]`: named in `slice-s1.md` § Fallbacks, exists in no emitter | dropped | the live code is `page.over-box` |

## F · Page findings

| element | evidence | class | note |
|---|---|---|---|
| `page.thin.accidental` / `page.thin.by-design` | `[test]` `test_a_thin_furniture_page_is_recorded_not_silently_dropped` · `[measured]` 2 (long-read A4 p10 at 15.2% of capacity, phone p15 at 21.8%) | kept | the story content that cannot fold keeps its sheet and says why |
| `page.folded` | `[test]` `test_a_one_line_page_folds_into_the_previous_page` | kept (test only) | |
| `page.unbalanced` | `[unproved]`: 0 occurrences, no test; its `why` reads "nothing is designed for the rest" while the plan separately writes `remainder_use` | amended — from a claim computed from the page box alone to a claim bound to the page's own `remainder_use`, because two authors now describe one remainder and nothing compares them | Findings 4 |
| `page.orphan-opener` | `[test]` 2 tests | kept (test only) | |
| `page.index` | `[test]` `test_an_edition_with_nothing_held_still_has_an_index_sheet` | kept | one code, two consumers: the page's own reason, and the index's `showcase_reason` (`TASK-DK0340`, ADR-0087) |
| `page.over-box` | `[test]` `test_a_page_rendered_taller_than_its_box_is_a_finding` | kept (test only) | 0 occurrences: every page fits |
| `page.furniture-mismatch` | `[test]` `test_a_short_furniture_reserve_is_a_finding` | kept (test only) | the only code that fails the build |
| `page.furniture-reserve-long` | `[test]` `test_a_reserve_longer_than_one_snapshot_prints_is_recorded_not_fatal` · `[measured]` 13 notices across 8 records | kept | reported, never refused (answers Q6) |
| `page.jump-missing` | `[test]` `test_a_page_that_ends_mid_story_prints_its_cue_and_the_snapshot_says_so` | kept (test only) | |
| `page.jump-mismatch` | `[unproved]` | proposal | emitted in `report.py`, never asserted, never fired |
| `pin.version-newer` | `[test]` `test_a_pin_that_names_an_item_prints_the_version_the_pool_holds_and_states_the_drift` | kept | the pin named the story and the story was updated: the current version prints and the drift is a record, not a refusal (`TASK-DK0334`) |
| `page.close` | `[measured]` 6 (every multi-page episode) | kept (measured only) | |
| `page.opening` | `[unproved]`: still shown in the study's sample contract; no emitter | dropped | a front page's reason is now its break reason |

## G · Identity, orientation and cues

| element | evidence | class | note |
|---|---|---|---|
| `identity.mixed` | `[test]` 2 tests · `[measured]` 4 (long-read A4 p6, p8; phone 2) | kept | names every piece with its block range |
| `opener.repeated` | `[measured]` 2 (long-read A4/phone p6: block 34 "Following" collapses into "The OpenAI Saudi spy caper") · `[rendered]` long-read A4 p7 | kept (measured only) | answers Q1's addition; no test names the code |
| `deck.repeated-in-note` | `[test]` 2 tests · `[measured]` 4 (image-heavy, sparse) | kept | answers Q2: the sentence prints once, as the note |
| `ledger.identity` | `[test]` `test_the_ledger_refuses_a_running_title_that_is_not_the_first_blocks` | kept (test only) | the witness refuses a mis-named page; 0 occurrences |
| `running_title` (page field) | `[test]` `test_a_page_is_named_by_the_material_its_first_body_block_belongs_to` · `[measured]` every page · `[rendered]` long-read A4 p1/p6/p7 | kept | |
| `jump_in` (page field) | `[test]` `test_a_continuation_cue_names_a_page_that_continues_the_named_story` · `[rendered]` long-read A4 p6 "continued from A5" | kept | |
| `jump_out` (page field) | `[test]` same · `[rendered]` long-read A4 p1 "Continued on A2" | kept | |
| cue suppression (no cue off a page that ends a story; none on the last page) | `[test]` `test_a_piece_that_already_printed_its_opener_prints_no_second_head`, `test_only_the_page_states_a_cue_so_a_reader_actually_meets_it` · `[rendered]` long-read A4 p6 has no out-cue though material follows | amended — from "a cue on every content page, by position" to "a cue only where the named story continues on the named page", because "Continued on A7" over another story is worse than none (answers Q9) | |
| `page.section` (the head's left label) | `[rendered]` long-read A4 p1/p6 prints the source name "Platformer" | kept (measured only) | one constant per edition, no test; whether the source's name belongs in the running head is not decided here |
| `note` + `drop_cap_block` (`is_stub`) | `[test]` `test_the_disclosure_prints_as_a_note_and_the_body_starts_after_it`, `test_a_stub_alone_does_not_count_as_the_front_start` · `[measured]` long-read A4 p1 notes [2, 3], drop cap block 4 | kept | one author for "what counts as a line of body" |
| `plate_block` | `[test]` `test_the_plate_is_never_the_excluded_metadata_image` · `[rendered]` long-read A4 p1 | kept | |
| `identity` (the page's list of pieces) | `[test]` `test_a_mixed_page_names_both_pieces_of_material_and_opens_the_second` · `[measured]` 3 pieces on long-read A4 p6 | amended — from "every segment that begins on the page is a piece" to "a piece is material, not a one-line mark", because a 1-block section mark is counted as a third piece on p6 while the reader meets two | Findings 5 |
| `identity_block` (first substantive block) | `[test]` `test_a_page_that_opens_with_a_divider_is_named_for_the_text_after_it`, `test_no_page_is_named_for_a_picture` · `[measured]` long-read A4 p6 block 22, p7 block 40 · `[rendered]` p6/p7 | kept | the single most consequential thing S1 earned |
| `LABELS` / `own_title` | `[measured]` 2 (image-heavy A4 p8 running head "closing matter") | kept (measured only) | a piece with no title prints under a label, never under the lead's title |
| `remainder_use` (page field) | `[unproved]` | amended — from a per-page annotation with two implementations to one, because `_remainder_use()` has no caller and iterates an empty tuple, while `_remainder_use_for_regions()` is the one the plan writes | Findings 4 |
| page-level `devices` and `structure` (a copy of the plan-level verdict) | `[measured]` every page carries them; their only reader is the surface's "why this page" drawer (`scripts/slice/surface/slice.js:175`) | dropped | one fact, two authors: the plan already states `devices` and `structure` at the top level |

## H · Devices and their parameters

| element | evidence | class | note |
|---|---|---|---|
| `figure.number-with-context` | `[test]` `test_a_quantity_with_context_is_printed_with_its_clause` · `[measured]` 5 (`42 states`, `12.6 percent`, `128 minutes`) | kept | carries `value`, `why`, `salience`, `skipped` |
| `figure.withheld` | `[test]` 3 tests | kept (test only) | |
| `figure.no-number-in-source` | `[test]` `test_a_sparse_item_withholds_the_gestures_instead_of_inventing_them` · `[measured]` 2 (sparse) | kept | |
| `quote.verbatim-sentence` | `[measured]` 5 | kept (measured only) | no test names it |
| `quote.no-verbatim-sentence` | `[test]` `test_a_lead_without_a_quotable_sentence_withholds_the_quote` | kept (test only) | |
| `plate.lead-image` | `[measured]` 4 | kept (measured only) | |
| `plate.no-image` | `[measured]` 2 (sparse) | kept (measured only) | |
| `plate.already-in-body` | `[measured]` 2 (synthetic) | kept (measured only) | the picture is withheld so it does not print twice and get called two gestures |
| `device.withheld-for-space` | `[measured]` 8 (image-heavy both shapes, long-read phone, synthetic phone) | kept (measured only) | a repeat no page made room for says so, instead of claiming it printed |
| `continuation.capacity-break` | `[measured]` 6 | amended — from "the break was by capacity" to the page's own break reason, because it is derived from `len(pages) > 1` and the same editions also break on `segment-start`, `picture-deferred`, `stranded-heading` and `widow` | Findings 6 |
| `continuation.not-enough-substance` | `[test]` `test_a_sparse_item_withholds_the_gestures_instead_of_inventing_them` · `[measured]` 2 (sparse) | amended — from "not enough substance" to `continuation.single-page`, because the condition is `len(pages) == 1`, not the material's length | a two-page edition of thin material would say `capacity-break` |

## I · Ledger findings

Two scopes, `ledger.` (plan) and `ledger.drawn.` (DOM). Each row is one suffix and both scopes,
so 15 kept rows and 8 proposal rows stand for 41 code spellings: 16 suffixes in two scopes, six
singular codes, and three binding codes. Every one of them occurs zero times on real material: a
ledger finding is a falsifier, not a decision.

| element | evidence | class | note |
|---|---|---|---|
| `.count` | `[test]` `test_a_plan_that_declares_coverage_and_emits_nothing_is_a_finding` | kept (test only) | class 3 |
| `.extra` | `[test]` | kept (test only) | |
| `.missing` | `[test]` | kept (test only) | |
| `.order` | `[test]` `test_the_ledger_names_a_page_whose_picture_is_drawn_behind_the_next_paragraph` | kept (test only) | |
| `.order-across-pages` | `[test]` `test_a_jump_is_named_at_the_first_and_the_last_page_pair` | kept (test only) | class 6 |
| `.text-missing` | `[test]` `test_an_emptied_paragraph_is_a_finding` | kept (test only) | |
| `.text-truncated` | `[test]` `test_no_drawn_paragraph_is_a_fragment_of_its_source_block` | kept (test only) | |
| `.text-mismatch` | `[test]` `test_a_paragraph_replaced_by_a_sentence_is_a_finding` | kept (test only) | |
| `.picture-missing` | `[test]` `test_a_removed_picture_is_a_finding` | kept (test only) | |
| `.picture-url-mismatch` / `-src-mismatch` | `[test]` `test_a_changed_image_url_in_the_plan_is_a_finding`, `test_a_changed_image_src_in_the_dom_is_a_finding` | kept (test only) | one row, two spellings, one per artifact |
| `.duplicated` | `[unproved]` | proposal | class 7's falsifier, never exercised |
| `.items-missing` | `[unproved]` | proposal | for list rows: the fixture has no list in a printed item |
| `.items-mismatch` | `[unproved]` | proposal | |
| `.picture-extra` | `[unproved]` | proposal | |
| `.picture-duplicated` | `[unproved]` | proposal | |
| `.picture-identity-unstated` | `[unproved]` | proposal | |
| `.repeat-not-in-source` | `[test]` 4 tests incl. `test_an_invented_quote_is_a_finding` | kept (test only) | class 1 |
| `.repeat-unlabelled` | `[test]` `test_the_drawn_quote_must_match_the_source_and_carry_its_label` | kept (test only) | |
| `.repeat-missing` | `[unproved]` | proposal | |
| `.omission-unstated` | `[unproved]` | proposal | class 9 — the one class-9 falsifier for held items has no test |
| `.unsupported-kind` | `[test]` `test_an_unknown_block_kind_is_a_finding_not_silence` | kept (test only) | 0 on all four snapshots |
| `.identity` | `[test]` `test_the_ledger_refuses_a_running_title_that_is_not_the_first_blocks` | kept (test only) | |
| binding: `missing-binding`, `stale-plan`, `stale-surface` | `[test]` `test_a_dom_snapshot_is_bound_to_its_plan_and_renderer`, `test_a_snapshot_that_cannot_be_trusted_is_reported_not_reconciled_to_zero` | kept | class 8 |

## J · Held, close, lead and constraints

| element | evidence | class | note |
|---|---|---|---|
| `held.not-in-this-slice` | `[test]` `test_a_held_item_is_a_justified_omission_with_a_reason` · `[measured]` 16 (3 long-read, 4 image-heavy, 1 synthetic) | amended — from a slice-scoped reason to a product reason, because a reader on the close page reads "not included in this slice" and the slice is not a thing a reader is in | Findings 7 |
| `held.omitted-for-space` | `[unproved]` | proposal | fires only when there is a held list and no page to spend; no record has both |
| `close.spent` | `[test]` `test_a_multi_page_close_carries_something_and_says_what` · `[measured]` 6 | kept | |
| `close.folded` | `[test]` `test_a_one_page_edition_has_no_close_page` · `[measured]` 2 (sparse) | kept | |
| `lead.most-paragraphs` | `[measured]` 8/8, with `params.order`, `paragraphs`, `of_items` | kept (measured only) | the only lead rule; no test names it |
| `text.verbatim` | `[test]` `test_invented_text_is_a_violation_not_a_display` | amended — from a prose sentence carried in the plan to a claim naming its falsifier (`.text-mismatch`, `.repeat-not-in-source`), because nothing compares the sentence to anything | class 2 |
| `body.once` | `[test]` `test_two_occurrences_of_one_url_are_two_pictures_both_accounted` | amended — same reason; its falsifier is `.duplicated`, which has no test | |
| `range.kept` | `[test]` `test_every_displayed_range_maps_to_the_frozen_input` | kept | the one constraint with a check that names it |
| `context.preserved` | `[test]` `test_a_quantity_with_context_is_printed_with_its_clause` | amended — same reason; its falsifier is `.repeat-not-in-source` on the figure's clause | |

## K · Evidence-binding states

`gate.py` and `manifest.py`. These are the vocabulary that decides whether the rest counts.

| element | evidence | class | note |
|---|---|---|---|
| `current` | `[test]` `test_a_capture_under_the_current_plan_and_surface_is_current` · `[measured]` 8 records | kept | |
| `not-captured` | `[test]` `test_a_page_nobody_captured_is_counted_and_not_an_error` · `[measured]` 6 captured of 78 pages | kept | a capture is a request for judgement, not a loop step |
| `unbound` | `[test]` 3 tests | kept | |
| `stale-plan` | `[test]` `test_a_changed_plan_invalidates_every_record_that_used_it` | kept | 0 stale records |
| `stale-surface` | `[test]` `test_a_changed_surface_invalidates_the_record_too` | kept | |
| `stale-pages` | `[test]` `test_a_page_count_mismatch_is_stale` | kept | |
| `stale-sidecar` | `[test]` 4 tests | kept | |
| `chrome-mismatch` | `[test]` `test_a_short_furniture_reserve_is_a_finding` (through the finding) · `[measured]` 0 | kept | the record that fails the build |

## L · The plan schema, beyond geometry

`schema: 1`. Geometry has its own home and is out of scope here.

| element | evidence | class | note |
|---|---|---|---|
| `schema`, `title`, `label`, `renderer` | `[test]` `test_the_geometry_is_one_home_and_the_plan_carries_it` asserts `renderer.kind` | kept | the label is what tells a reader this is not the product reader |
| `lead` | `[test]` + `[measured]` 8/8 | kept | `item` + structured `reason` |
| `devices`, `structure` | `[test]` `test_every_device_used_or_withheld_carries_a_structured_reason` · `[measured]` every record | kept | the only home for a verdict; the page-level copies are dropped (§ G) |
| `constraints` | `[test]` none names them | amended (as in § J) | |
| `held`, `held_omitted` | `[test]` `test_a_held_item_without_a_destination_prints_no_link` | kept | `url: null` and no href fallback |
| `segments` | `[test]` `test_boundaries_come_from_the_payloads_own_structure` | kept | |
| `unresolved` | `[test]` `test_an_unresolved_boundary_reaches_the_page_that_carries_it` · `[measured]` 2 per long-read/image-heavy shape | amended — from a key that means "a boundary I could not establish" while the ledger's `unresolved` means "a block kind I cannot render" to one word per meaning, because the plan's `unsupported` block kind already uses the second word | two meanings, one word |
| `exclusions` | `[test]` `test_sponsor_copy_is_excluded_with_a_reason_and_nothing_else_is` | kept | `codes` carries both the exclusion and its evidence |
| `accounting` | `[test]` `test_printed_plus_excluded_equals_source_per_kind` — **which the real artifacts fail** | amended — from a shipped summary to a checked one, because it disagrees with the ledger by the number of excluded duplicate figures | Findings 3 |
| `pagination` | `[test]` `test_the_break_carries_its_reason_and_the_numbers_that_caused_it` | kept | method string + per-page blocks and `used_px` |
| `pages` | `[test]` `test_every_displayed_range_maps_to_the_frozen_input` | kept | |
| page `reason`, `ranges`, `passages`, `pictures`, `used_px`, `fits`, `shrunk`, `overflow_px` | `[test]` `test_the_break_carries_its_reason_and_the_numbers_that_caused_it`, `test_pages_fit_the_content_box_and_lose_nothing` | kept | |
| page `counts`, `archive`, `list` | `[test]` `test_a_multi_page_close_carries_something_and_says_what` | kept | the close page carries `url: null` rows |
| page `section_opener` | `[test]` `test_a_piece_that_already_printed_its_opener_prints_no_second_head` | kept | `prints: as-title` vs an opener |
| page `regions`, `wide`, `span` | `[unproved]` as vocabulary — no test reads `regions`, and the surface reads it for the drawer only | proposal | the block geometry a region carries is real geometry; what it *names* is not yet decided |

Two page fields are classified in § G and not counted twice here: `remainder_use` (amended) and
the page-level `devices` / `structure` copies (dropped).

---

## What this pass changed in the engine

Vocabulary the slice **earned** — it did not exist before S1, and each line has its evidence.

1. **A page is named for its first substantive block.** `SUBSTANTIVE_KINDS` + `_identity_block`,
   and the witness that refuses a mismatch (`ledger.identity`). `[test]`
   `test_a_page_is_named_by_the_material_its_first_body_block_belongs_to`,
   `test_no_page_is_named_for_a_picture`, `test_the_ledger_refuses_a_running_title_that_is_not_the_first_blocks`.
   `[rendered]` long-read A4 p6 heads "The states come for OpenAI" over that story's tail; the
   story that opens on p7 prints its own title. Before: p6 was headed "The OpenAI Saudi spy caper"
   over blocks 21–24 of the other story (failure class 1).
2. **Source order is asserted across a page break.** `_compare_source_order`, `order-across-pages`,
   `_deferred` removing both sides so a move does not re-pair every later block. `[test]` the eight
   tests in `test_composition_source_order.py`. `[measured]` ledger findings 0 on all four
   snapshots.
3. **A move is recorded, with its direction bounded.** `pagination.picture-deferred` carries
   `kind`, `block`, `from_page`, `to_page`, `needed_px`, `room_px`, `floor_px` and a `why`;
   answers Q7 makes the direction the rule. `[test]`
   `test_a_front_picture_that_waits_behind_the_readers_start_is_not_a_reorder`,
   `test_the_room_a_deferred_picture_did_not_use_is_not_spent_behind_it`. `[measured]` 8 moves, all
   later: long-read phone block 24 (9→10, needed 93.7 against room 23.7), block 55 (13→14, 86.2 /
   60.8); image-heavy phone block 61 (22→23, 246.9 / 44.9).
4. **The plate is chosen from the plan's non-excluded rows.** `plate_block`, and the renderer no
   longer reads `item.image`. `[test]` `test_the_plate_is_never_the_excluded_metadata_image`,
   `test_the_renderer_draws_the_plan_plate_not_the_metadata_image`. `[measured]` long-read A4 p1
   plate block 1, block 0 excluded as `excluded.sponsor`; `[rendered]` p1.
5. **The cue is the page's own field, printed in the folio.** `jump_in`/`jump_out`, suppression off
   a story's last page. `[test]` `test_only_the_page_states_a_cue_so_a_reader_actually_meets_it`,
   `test_a_continuation_cue_names_a_page_that_continues_the_named_story`. `[measured]` the reserve
   this cost is now 0 story height: `furniture_reading` 139.5 → 51.5 with both numbers and both
   dates in `geometry.py`. `[rendered]` long-read A4 p1 `Continued on A2`; p6 no out-cue.
6. **A boundary the rules cannot establish is named, not invented.** `boundary.unresolved`, printed
   on the page that carries it. `[test]` two tests in `test_composition_segments.py`. `[measured]` 8.
7. **The page box lives in one home.** `geometry.py` carries the numbers, the plan ships them, the
   surface sets them as CSS variables. `[test]` `test_the_geometry_is_one_home_and_the_plan_carries_it`,
   `test_the_renderer_reads_the_geometry_and_declares_no_width_of_its_own`. `[measured]` 8/8 records
   fit the box; 0 unused remainder in 72 page records.
8. **A witness that may refuse a plan.** The ledger reconciled twice, and a snapshot counts only
   when bound to this plan and this surface. `[test]` `test_a_dom_snapshot_is_bound_to_its_plan_and_renderer`.
   `[measured]` 8 current, 0 stale.
9. **A generous reserve is reported, not refused.** `page.furniture-reserve-long` in
   `RECORDED_CODES`. `[test]` `test_a_reserve_longer_than_one_snapshot_prints_is_recorded_not_fatal`.
   `[measured]` 13 notices; the gate exits 0 (answers Q6, and this was defect D).
10. **A start is readable body, not any line.** `is_stub` used by both the counter and the print
    path; `note` + `drop_cap_block`. `[test]` `test_a_stub_alone_does_not_count_as_the_front_start`.
    `[measured]` long-read A4 p1 notes [2, 3], drop cap block 4 (401 characters).
11. **Two openers in a row are one.** `opener.repeated`. `[measured]` long-read A4/phone p6.
12. **Material with no title prints under a label, never the lead's.** `LABELS`, `own_title`.
    `[measured]` image-heavy A4 p8 "closing matter".

## Dropped or demoted

| element | why | where it is now |
|---|---|---|
| `pagination.short-column` | declared in `report.RECORDED_CODES`, emitted by nothing, tested by nothing | a dead entry in the recorded set. Removing it changes no behaviour |
| `pagination.image-shrunk` | named in `slice-s1.md` § Fallbacks exercised; no emitter | the live code is `pagination.picture-shrunk`. The study's table is stale, and I may not edit it |
| `pagination.page-overflows` | named in the same table; no emitter | the live code is `page.over-box` |
| `page.opening` | the study's sample contract still shows it; no emitter | a front page's reason is its break reason now |
| page-level `devices` + `structure` | a second copy of the plan-level verdict | one reader (the debug drawer). Dropping it is a code change; see `questions.md` S2-4 |
| `remainder_use` (two implementations) | one has no caller and iterates an empty tuple | amended to one author; `page.unbalanced` must read it |
| `page.unbalanced` as computed | its `why` states what the plan separately records | amended, not dropped: the refusal is right, its author is wrong |
| `break.folded`, `break.balanced`, `break.block-too-tall`, `boundary.sponsor-end`, `boundary.held`, `segment.other`, `held.omitted-for-space`, `page.jump-mismatch` | **demoted to proposal**, not dropped: they are live, and none has a test, an occurrence or a page | a proposal costs no work under "build only what S2 kept" |

## Still proposals

Seventeen proposal rows, in three groups: nine codes already in the contract, eight ledger
falsifier rows, and three things that are not vocabulary yet.

**In the contract, proved by nothing (9).** `segment.other` · `boundary.sponsor-end` ·
`boundary.held` · `break.folded` · `break.balanced` · `break.block-too-tall` ·
`held.omitted-for-space` · `page.jump-mismatch` · the page field `regions` as vocabulary.

**Ledger falsifiers no test has tripped (8 rows, 16 code spellings).** `duplicated` · `items-missing` ·
`items-mismatch` · `picture-extra` · `picture-duplicated` · `picture-identity-unstated` ·
`repeat-missing` · `omission-unstated`. These are the suffixes that class-7 and class-9 defects
would trip.

**Not in the contract, needing its own proof (3).**

1. **`paragraph.continued`.** Decided today: a paragraph may continue onto the next page, broken at
   a line boundary, recorded with both pages and the lines each side, no fewer than two lines
   either side, no mid-line break, no hyphen across the break. It exists in no emitter. It needs a
   test that fails when a paragraph is split at one line, and a record a reader can check.
2. **A stance field for "what a number is".** Seed item 2. Today a figure is a regex plus
   `_justify`/`_meaning` in `contract.py`; a stance file would make it data.
3. **The archetypes, the banker and the sequence pass.** Named by ADR-0072, exercised by nothing
   (see § "Not decided").

**A missing register (1).** `BOUNDARY_CODES` and `EXCLUSION_CODES` promise that a code outside them
is a test failure. No test reads either tuple. Two emitted codes are undeclared
(`boundary.duplicate-figure`, `excluded.sponsor`). A register that is not read is a proposal about
auditing, not an audit: one test, `set(emitted) <= set(declared)`, would have made most of this
document unnecessary.

## Not decided, and what would prove it

| question | state | what would prove it |
|---|---|---|
| the seven page archetypes (ADR-0072) | never exercised: every page is `front`, `reading` or `close` | a page whose role is refused with a reason when it cannot fill the role (F2's first acceptance test) |
| the banker (type-size-versus-fit trade) | never exercised: `font_px` is 18 / 17 from `geometry` and no page trades size for fit | a snapshot where a page can only be filled by a different step, and a recorded refusal when it cannot |
| the sequence pass (which story goes where, at what rank) | never exercised: the lead is `lead.most-paragraphs`, the rest are held | a ranked edition on one snapshot with every rank carrying `{kind, code, params}` and a reader-visible order |
| the 8-line front target on A4 | `pagination.front-short` fires on the three A4 fronts that have material (6, 4, 6 readable lines of 8) and on none of the phone fronts — the reverse of the S1f note | an owner decision, then a measured round: plate at natural height versus a paragraph on p1 |
| the measure (73 characters at A4) | 73 is inside the reading floor's upper end (45–75) and was chosen to remove dead air, not tuned | a typographic round; F1's ten-step scale is still unused by any plan |
| the phone page box against the real reader | the reader draws a fixed 390×844 sheet and scales it; it does not paginate. Nothing here is a claim about the product reader | a seam in the reader that draws a plan; until then every `[rendered]` line is the intermediate surface |
| the source's name in the running head (`page.section`) | rendered ("Platformer"), one value per edition, no test | a decision: is the source the paper's label or the story's? ADR-0068's rule and this field disagree |
| whether a one-block section mark is a "piece" (3 on p6) | `identity` says three, the reader meets two | a test that a mark which collapses into a title is not a piece |
| `synthetic` as a class proof | it proves the wrapping-head class is caught; it does not prove that other material fits | the four frozen snapshots on F2–F5, not the fixture |

## The four seed questions

From `slice-s1.md` § "What the engine must be able to do". Item 1 is more proved than that
section's wording says; I state what exists now.

### 1 · Move a block and say so

**What S1 proved.** Two halves.
(a) *Order across a break is checked.* `backend/tests/test_composition_source_order.py` (8 tests)
reconciles the drawn order against the source order across a page break, and `_deferred` removes
the moved item from both sides so a legal move does not re-pair the page. `[test]` `[measured]`
0 ledger findings, per the counted table in `slice-s1.md` § "The ledger, counted on four
snapshots".
(b) *A picture's move is recorded.* `pagination.picture-deferred` carries `kind`, `block`,
`from_page`, `to_page`, `needed_px`, `room_px`, `floor_px` and a `why`; `break.picture-deferred`
is the page's reason. `[measured]` 8 picture moves, every one of them later in reading order:
long-read phone block 24 (9→10, needed 93.7 against a room of 23.7), block 55 (13→14, 86.2 / 60.8);
image-heavy phone block 61 (22→23, 246.9 / 44.9). The direction rule (later only, never earlier) is
answers Q7, and it is enforced by the source-order check rather than by a test of its own.

**What it did not prove.** There is **no general displacement record**. The pull quote is hoisted
to the top of page 1 while its block is sixth; the plan says `repeats: true` and the reader gets
the labelled repeat, but no field says "moved from block 5 to region 1 of page 1". A paragraph
cannot be moved at all: it is placed whole or pushed whole. `paragraph.continued` does not exist.
And nothing *reads* a move record: the ledger checks order, not displacement.

**Verdict.** `must` in the next slice, and it is the smallest of the four pieces of work: one
record shape (which the deferral already has) plus one check that reads it.

### 2 · Decide what a number is as data

**What S1 proved.** The refusal path is real and auditable. `figure.withheld` with `why`, the
considered-and-rejected numbers in `params.skipped`, `salience`, and the noun rule ("42 states",
"128 minutes", "12.6 percent"). `[test]` 3 tests plus `test_a_rejected_number_is_recorded_even_when_another_number_is_used`.
`[measured]` `2023` is skipped as `parenthetical` on long-read; the figure prints `42 states`.

**What it did not prove.** That a number is *important*. `[unproved]` The rule is still a regex
plus `_justify` and `_meaning` in `contract.py`; there is no stance field, and the study's own
words are "it cannot say the number is the important one".

**Verdict.** `later`. Nothing in the next slice depends on it, the year case is already refused
and recorded, and a stance contract is F1's job. Doing it now would add a data model to hide one
heuristic.

### 3 · Choose the break by what a page can hold

**What S1 proved.** The most proved item. `[test]` `test_the_geometry_is_one_home_and_the_plan_carries_it`,
`test_pages_fit_the_content_box_and_lose_nothing`, `test_a_two_line_widow_is_pushed_to_the_next_continuation_page`.
`[measured]` 8/8 records fit (A4 1122.5 of 1122.52, phone 844.0 of 844.0), 31 A4 pages and 47
phone pages, every page carries a break reason, 0 pages with an unused remainder. The 3,814px
continuation is gone. `[rendered]` long-read A4 p1/p6 and phone p1/p8/p9 are page-sized.

**What it did not prove.** Three things.
(a) A paragraph cannot continue; every paragraph is whole, so a page ends where a paragraph ends
(now decided, not built: `paragraph.continued`).
(b) The phone's page box is the intermediate surface's. The real reader draws a fixed sheet and
scales it, so "the phone paginates" is `[unproved]` for the product.
(c) The A4 measure is 73 characters, chosen to remove dead air.

**Verdict.** `must`, but after item 1: the paragraph split is a recorded move, and a split born
without a move record is a second vocabulary.

### 4 · Account for what it did not print, twice

**What S1 proved.** Both halves exist.
*Stories held:* `held.not-in-this-slice` with `{blocks, order}`, the close page's rows with
`url: null`, no href fallback. `[test]` `test_a_held_item_is_a_justified_omission_with_a_reason`,
`test_a_held_item_without_a_destination_prints_no_link`.
*Source text not emitted:* the ledger, per block, at plan and DOM level, with pictures by
occurrence *and* asset identity. `[measured]` 0 findings, 0 `unresolved` block kinds, on four
snapshots at two shapes; omissions 3 / 4 / 0 / 1; and the falsifiers are tested — an emptied
paragraph, a removed picture, a swapped URL, an invented quote, an unknown kind each produce a
finding.

**What it did not prove.** Three gaps, one of them a defect.
(a) `accounting` (the plan's own summary) does not count an excluded duplicate figure, so
`printed + excluded = source` is short by 1 on long-read and on image-heavy while the ledger is
right. Findings 3.
(b) The phone's findings never reach the manifest record (`manifest.findings_for` reads
`contract-a4.json` only, and only for the a4 record). Findings 2.
(c) `held.not-in-this-slice` is a slice-scoped reason on a page a reader reads.

**Verdict.** `must`, first: it is the falsifier for the other three, and it is 90% built.

### The order

**4 → 1 → 3 → 2.** Each line says what it unblocks, what it costs, and what breaks out of order.

| rank | item | unblocks | costs | breaks if done out of order |
|---|---|---|---|---|
| 1st | **4 · account twice** | everything: a move record, a paragraph split and a rank are all checked by the same ledger. It is the only item that can prove the others | the least of the four: one missing subtraction in `accounting`, one filter in `manifest.findings_for`, one reason renamed. The ledger itself is built and clean | Done after 1: a move record exists that nothing verifies. Done after 3: a split exists that the accounting cannot count, so the first `paragraph.continued` is a silent loss of a block's place |
| 2nd | **1 · move a block and say so** | item 3's split, item 4's verification of a move, and a reader for displacement | one record shape (the deferral already has it: `kind`, `block`, `from_page`, `to_page`, `reason`) plus one check that reads it | Done after 3: `paragraph.continued` is born as a bespoke field beside `picture-deferred` — a second move vocabulary, which is the class-7 defect this document exists to prevent |
| 3rd | **3 · break by what a page can hold** | a page that ends where a paragraph can be broken, which is what turns the 31 A4 pages into fewer, better pages | the real work of the four: a line-level measurement. The paginator knows block heights, not line boxes, so this needs the probe to record line geometry | Done before 1: the split has no record and no direction rule. Done before 4: the split cannot be counted, so a moved block reads as a lost one |
| 4th | **2 · a number is data** | nothing in the next slice. It deletes one heuristic (`_justify`, `_meaning`) and it belongs with F1's type scale and stance file | a stance contract and a field, plus a migration of the figure's `salience` | Done first: it buys no proof for 1, 3 or 4, and it fixes a rule that already refuses the `2023` case honestly |

The one real conflict is **1 before 3**, and it is why this order is a question to the owner
(`questions.md` S2-3). The others do not conflict: 4 is first under any reading, and 2 is last
under any reading.

## Findings

Defects I saw and did not fix. Each names its evidence and the check that would catch it.

1. **The vocabulary register is not read.** `segments.BOUNDARY_CODES` and `segments.EXCLUSION_CODES`
   say "a code not declared here is a test failure". Nothing reads either tuple. Two emitted codes
   are undeclared: `boundary.duplicate-figure` (8 occurrences) and `excluded.sponsor` (8). One test
   — asserted emitted codes are a subset of the declared ones — would have found both, and would
   make this audit mechanical. `[measured]` + reading the emitters.
2. **The phone's findings never reach the manifest.** `scripts/slice/manifest.py:283` attaches
   findings for the a4 shape only, and `findings_for` reads `contract-a4.json` and whitelists five
   codes. The saved `contract-phone.json` files carry `pagination.front-short` (image-heavy 5/8
   lines, sparse 6/8) and `page.thin.accidental` (long-read p15 at 21.8%) that no manifest record reports.
   `[measured]` the two artifacts disagree on disk.
3. **`accounting` disagrees with the ledger.** `contract.accounting` counts an excluded block only
   when its segment kind is excluded (`EXCLUDED_KINDS`), so an `excluded.duplicate-figure` block is
   neither printed nor counted: long-read 64 source, 53 printed, 10 excluded (gap 1 = block 63);
   image-heavy 65 / 63 / 1 (gap 1 = block 64). The ledger's own `excluded` list has both blocks.
   `test_printed_plus_excluded_equals_source_per_kind` passes because its fixture has no duplicate
   figure. Class 7. `[measured]` the four plans.
4. **The remainder has two authors.** `page.unbalanced` is computed from the page box alone and its
   `why` says "nothing is designed for the rest"; `plan.py:420` writes `remainder_use` from the
   story's regions and nothing compares them. The second implementation, `_remainder_use(page)`,
   has no caller and evaluates `any(... for region in ())`, which is always `False`.
   `[measured]` 0 occurrences of the finding; reading the emitters.
5. **A one-block mark is counted as a piece.** long-read A4 p6 reports three pieces of material
   (the story's tail, the 1-block mark "Following", the next story), and the reader meets two.
   `opener.repeated` already knows the mark is not a piece; `identity` does not. Class 6.
   `[measured]` `contract-a4.json` page 6.
6. **`continuation.capacity-break` claims a cause it did not measure.** The structure verdict is
   derived from `len(pages) > 1`, so it says "capacity" on editions that also break on
   `segment-start` (3), `picture-deferred` (6), `stranded-heading` (3) and `widow` (1). Class 2:
   the claim is not compared with the page reasons it summarises. `[measured]`.
7. **Held items carry a slice-scoped reason to a reader.** `held.not-in-this-slice` prints as
   `list[].reason` on the close page and the study records the visible words "not included in this
   slice". `[test]` + `[measured]` 16`. This is a product-facing reason for a demo decision.
8. **`params.why` carries prose on at least eight codes.** I read it in `segment._closing_run`
   (`excluded.sponsor-copy`), `_figure` (`figure.*`), `_resume` (`boundary.unresolved`),
   `pagination.picture-deferred`, `page.thin.accidental`, `page.thin.by-design`, `page.unbalanced`, `held.omitted-for-space` and
   `deck.repeated-in-note`; a scan of the four contracts finds more, because nested params inherit
   their parent's code. The structured part is `{kind, code}`; the prose is the operator's note.
   Not a defect — a seam: no consumer may read `why`. `[measured]` the four contracts.
9. **`boundary.unresolved` is exact enough to be worth keeping, and it fires twice per snapshot.**
   Not a defect, a note: on long-read it fires at block 36 (`short standalone paragraph`), a
   2-word line inside a section. The seam is real and the page says so; the underlying rule
   (a short standalone paragraph could open a section or sit inside one) is undecided by design.
   Class 10's neighbour: it names the ambiguity instead of guessing. `[measured]`.

## How to re-audit this in one command

The document above is mechanical except for its reading of intent. The register that would make
it mechanical is declared and unread (Finding 1). After that test exists:

```bash
# every emitted code, per artifact, against the declared register
uv run pytest backend/tests/test_composition_vocabulary.py -q     # does not exist yet
# the counts this document quotes
PYTHONPATH=backend uv run --project backend python scripts/slice/manifest.py
```

Until then the honest statement is the one in § "Still proposals": the vocabulary a page can
exercise is proved; the vocabulary a page has never exercised is a proposal with a name, and this
document lists all seventeen.

---

## Corrections (review Q82 §7, recorded 2026-11)

Two sentences in this study are wrong about the tree it ships with. Both are corrected here, in
the study's own voice, with the revision each is demonstrable at. The rows above keep their
decision; the register (`backend/app/composition/intent/vocabulary.py`) carries the class.

1. **`paragraph.continued` is not a proposal with no emitter.** § "Still proposals" says "It
   exists in no emitter." That was true at `fb5cc60`, this study's own commit, and false from
   `7493e8c` — the same day, and before this repository's base `f24ad24` — which emits it from
   `contract.py`, `folding.py`, `pagination.py` and `plan.py`, with six tests naming it. The
   register classes it `exercised`, in triage family `N`.
2. **`page.regions` is not a drawer-only field.** § L says "the surface reads it for the drawer
   only". At `fb5cc60` the surface's `story(region, page)` draws each region's blocks
   (`scripts/slice/surface/slice.js`), so the field is rendered content, not debug data. The
   field's *vocabulary* remains a proposal — no test reads it — but its use does not.

### Six names the code has left behind

These keep their study rows and their register rows; the register class is `historical`, and the
mapping is the policy. ADR-0075 distinguishes the two repeat codes and never lets one stand for
the other.

| name | what the code says now |
|---|---|
| `pagination.image-shrunk` | `pagination.picture-shrunk` |
| `pagination.page-overflows` | `page.over-box` |
| `page.opening` | a front page's reason is its break reason |
| `boundary.duplicate-figure` | `picture.identity-uncertain` (ADR-0075 amendment 2) |
| `excluded.divider` | `separator.divider`, never `picture.repeat` |
| `excluded.duplicate-figure` | `picture.repeat`, never `separator.divider` |
