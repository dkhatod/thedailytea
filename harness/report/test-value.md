test-value — what each test is worth (nothing is deleted; this is a report)

measured: tree 03e6e9ff2 · window 2026-12-13T20:19:50..2026-12-16T04:53:54 · kill maps 2026-12-16T04:48:27+00:00..2026-12-16T04:53:54+00:00 · kill maps built at 2755e4631 · lake runs 2026-12-13T20:19:50..2026-12-15T06:55:21 (128 run(s) in the lake, 0 recorded at this tree)
           window edges compare kill maps (UTC +00:00) with lake runs (the recorder's local clock, no offset): treat an edge as +-the local offset
kill maps: 3 module(s), 36 mutants, 297.8s of mutation, 47 test files inside them; every killer recorded (no -x); 3/3 source=importers (no per-line coverage rows read); killed/survived[/invalid]: api/v1/editions 0/12 (10 files selected) · main 8/3/1 (12 files selected) · services/compose 1/11 (37 files selected)
defect corpus: 14 caught / 19 replayed; 45 nodeid(s) in this tree, 41 no longer collected
refusal codes: 246 asserted (243 owned by one test); census: backend/tests/test_reason_coverage.py
cost: 5049 known / 8885 tests, 14 file(s) with peak MB; flake: named for 8089 test(s)
classes: unmeasured 8093 · redundant 20 · load-bearing 380 · declared 0 · unproven 392   of 8885 tests

THE FINDING
unmeasured: 8093 of 8885 tests — the model is BLIND, not exonerating: 3 app module(s) have a kill map
redundant: 20 of 8885 tests — another test covers every break they notice; read it against the unmeasured count above, never alone
unproven: 392 of 8885 tests — inside the modules a kill map covers, and no signal earned them
  their cost: 0.2s known for 47 of them; 345 have no measured duration (never counted as cheap)
  a survivor is bounded by the map's reach: in the 3 module(s) mapped source=importers the whole importer set ran for every mutant, so 0 killed there says those importers notice none of these breaks — never that the module's tests are worthless

LOAD-BEARING (380)
       ?s  backend/tests/test_archive_compose.py::test_a_flagged_block_prints_an_old_unseen_story  [refusal-code]
     0.0s  backend/tests/test_composition_metamorphic.py::test_the_public_walk_refuses_ceiling_loss_instead_of_printing_partly  [refusal-code]
     0.0s  backend/tests/test_composition_metamorphic.py::test_conservation_also_holds_when_the_ceiling_takes_the_tail  [refusal-code]
     0.0s  backend/tests/test_composition_metamorphic.py::test_presented_display_states_the_look_and_only_what_negotiated_it  [refusal-code]
     0.0s  backend/tests/test_composition_metamorphic.py::test_a_negotiated_or_refused_look_is_stated_on_its_own_placement  [refusal-code]
     0.0s  backend/tests/test_config.py::test_corpus_parameters_are_known_env_vars  [defect-catch]
     0.0s  backend/tests/test_curated_agenda.py::test_the_local_desk_prints_the_week_ahead_and_states_the_window  [refusal-code]
     0.0s  backend/tests/test_curated_agenda.py::test_a_day_with_no_events_prints_no_agenda_and_says_why  [refusal-code]
     0.0s  backend/tests/test_curated_agenda.py::test_a_listing_that_states_no_clock_stays_in_more  [refusal-code]
     0.0s  backend/tests/test_curated_blocks_layout.py::test_a_slot_nothing_filled_prints_what_it_can_and_says_so  [refusal-code]
     0.0s  backend/tests/test_curated_board.py::test_the_page_fills_or_says_how_much_air_it_left  [refusal-code]
     0.1s  backend/tests/test_curated_body_cut.py::test_no_fit_demotes_a_long_feature_to_a_row  [refusal-code]
     0.0s  backend/tests/test_curated_body_cut.py::test_head_and_tail_state_the_same_body_minutes  [refusal-code]
     0.0s  backend/tests/test_curated_body_cut.py::test_a_demoted_lead_is_recut_once_and_states_why  [refusal-code]
     0.0s  backend/tests/test_curated_body_cut.py::test_one_recut_bound_keeps_the_next_lead_at_its_featured_cut  [refusal-code]
     0.0s  backend/tests/test_curated_book.py::test_an_unreconcilable_folio_raises_in_dev_and_is_a_finding_in_the_nightly  [refusal-code]
     0.0s  backend/tests/test_curated_breaks.py::test_a_topic_shift_is_a_scored_reason  [refusal-code]
     0.0s  backend/tests/test_curated_breaks.py::test_a_break_before_a_subhead_scores_more  [refusal-code]
     0.0s  backend/tests/test_curated_breaks.py::test_a_picture_between_the_paragraph_and_the_subhead_keeps_the_preference  [refusal-code]
     0.0s  backend/tests/test_curated_breaks.py::test_a_break_before_ordinary_prose_gets_no_subhead_bonus  [refusal-code]
     0.0s  backend/tests/test_curated_breaks.py::test_a_full_stop_outscores_a_dash_an_ellipsis_and_an_open_quote  [refusal-code]
     0.0s  backend/tests/test_curated_breaks.py::test_each_penalty_states_its_own_reason  [refusal-code]
     0.0s  backend/tests/test_curated_breaks.py::test_a_balanced_quotation_is_not_penalised  [refusal-code]
     0.0s  backend/tests/test_curated_breaks.py::test_a_curly_open_quote_is_penalised  [refusal-code]
     0.0s  backend/tests/test_curated_breaks.py::test_a_break_in_front_of_a_list_a_code_block_or_a_quotation_scores_less  [refusal-code]
     0.0s  backend/tests/test_curated_breaks.py::test_a_break_in_front_of_another_paragraph_is_not_penalised  [refusal-code]
     0.0s  backend/tests/test_curated_breaks.py::test_a_break_with_no_merit_and_no_fault_still_states_why  [refusal-code]
     0.0s  backend/tests/test_curated_clean_panels.py::test_the_not_text_reason_states_what_it_measured  [refusal-code]
     0.0s  backend/tests/test_curated_closing_plate.py::test_the_last_page_prints_one_tile_per_page_inside_its_room  [refusal-code]
       ?s  backend/tests/test_curated_cover_promise.py::test_the_edition_minute_covers_the_words_the_paper_prints  [refusal-code]
     0.0s  backend/tests/test_curated_covers.py::test_a_phone_sections_cover_keeps_the_lead_and_drops_the_cast  [refusal-code]
       ?s  backend/tests/test_curated_critic_counts.py::test_a_keyed_count_of_one_that_prints_a_plural_is_refused  [refusal-code]
       ?s  backend/tests/test_curated_critic_counts.py::test_a_keyed_zero_cell_is_refused  [refusal-code]
       ?s  backend/tests/test_curated_critic_counts.py::test_a_minute_word_with_no_figure_is_refused  [refusal-code]
     0.0s  backend/tests/test_curated_critic_membership.py::test_a_more_row_stated_as_a_cut_continuation_is_not_a_second_print  [defect-catch]
     0.0s  backend/tests/test_curated_critic_readings.py::test_a_cover_without_a_stated_layout_fails  [refusal-code]
     0.0s  backend/tests/test_curated_critic_readings.py::test_a_rival_block_that_outranks_the_stated_lead_is_named  [refusal-code]
     0.0s  backend/tests/test_curated_critic_readings.py::test_a_cover_picture_printed_again_inside_is_named  [refusal-code]
       ?s  backend/tests/test_curated_crown.py::test_a_crown_stands_only_on_a_page_the_walk_cleared  [refusal-code]
       ?s  backend/tests/test_curated_crown.py::test_a_crown_never_raises_the_cast_penalty_or_costs_a_passing_spread  [refusal-code]
  … 340 more (--json has every row)

REDUNDANT (20)
     0.4s  backend/tests/test_appearance_contract.py::test_openapi_exposes_appearance_contract  [subset: backend/tests/test_main.py::test_readyz_reports_503_without_a_database kills all 1 of its mutants and more]
       ?s  backend/tests/test_http_telemetry.py::test_unset_performance_dir_writes_nothing  [subset: backend/tests/test_main.py::test_readyz_reports_503_without_a_database kills all 3 of its mutants and more]
       ?s  backend/tests/test_http_telemetry.py::test_request_writes_one_span_naming_the_route_template  [subset: backend/tests/test_main.py::test_readyz_reports_503_without_a_database kills all 3 of its mutants and more]
       ?s  backend/tests/test_http_telemetry.py::test_path_ids_collapse_to_the_template  [subset: backend/tests/test_main.py::test_readyz_reports_503_without_a_database kills all 3 of its mutants and more]
       ?s  backend/tests/test_main.py::test_healthz_is_liveness  [subset: backend/tests/test_main.py::test_readyz_reports_503_without_a_database kills all 3 of its mutants and more]
       ?s  backend/tests/test_main.py::test_request_id_header_is_generated  [subset: backend/tests/test_main.py::test_readyz_reports_503_without_a_database kills all 3 of its mutants and more]
       ?s  backend/tests/test_main.py::test_request_id_header_is_propagated  [subset: backend/tests/test_main.py::test_readyz_reports_503_without_a_database kills all 3 of its mutants and more]
       ?s  backend/tests/test_main.py::test_redaction_filter_handles_formatted_credentials  [twin: same 3 kill(s) as backend/tests/test_main.py::test_log_lines_are_structured_json_with_request_id]
       ?s  backend/tests/test_openapi_artefact_is_fresh.py::test_committed_openapi_json_is_fresh  [subset: backend/tests/test_main.py::test_readyz_reports_503_without_a_database kills all 1 of its mutants and more]
       ?s  backend/tests/test_openapi_artefact_is_fresh.py::test_the_committed_client_names_every_schema_the_spec_declares  [subset: backend/tests/test_main.py::test_readyz_reports_503_without_a_database kills all 1 of its mutants and more]
       ?s  backend/tests/test_openapi_edition_fields.py::test_edition_item_entry_exposes_the_identity_fields  [subset: backend/tests/test_main.py::test_readyz_reports_503_without_a_database kills all 1 of its mutants and more]
       ?s  backend/tests/test_openapi_edition_fields.py::test_edition_item_entry_exposes_the_reading_fields  [subset: backend/tests/test_main.py::test_readyz_reports_503_without_a_database kills all 1 of its mutants and more]
       ?s  backend/tests/test_openapi_edition_fields.py::test_edition_item_entry_exposes_the_placement  [subset: backend/tests/test_main.py::test_readyz_reports_503_without_a_database kills all 1 of its mutants and more]
       ?s  backend/tests/test_openapi_edition_fields.py::test_edition_detail_exposes_the_frozen_page  [subset: backend/tests/test_main.py::test_readyz_reports_503_without_a_database kills all 1 of its mutants and more]
       ?s  backend/tests/test_openapi_edition_fields.py::test_edition_list_declares_its_response_model  [subset: backend/tests/test_main.py::test_readyz_reports_503_without_a_database kills all 1 of its mutants and more]
     0.1s  backend/tests/test_signup_rules.py::test_unknown_field_is_rejected_so_role_cannot_be_chosen  [subset: backend/tests/test_main.py::test_readyz_reports_503_without_a_database kills all 3 of its mutants and more]
     0.0s  backend/tests/test_signup_rules.py::test_validation_error_does_not_echo_the_password  [subset: backend/tests/test_main.py::test_readyz_reports_503_without_a_database kills all 3 of its mutants and more]
     0.1s  backend/tests/test_signup_rules.py::test_missing_password_is_a_validation_error  [subset: backend/tests/test_main.py::test_readyz_reports_503_without_a_database kills all 3 of its mutants and more]
       ?s  backend/tests/test_worker_observability.py::test_compose_failure_emits_safe_correlated_event  [twin: same 3 kill(s) as backend/tests/test_main.py::test_log_lines_are_structured_json_with_request_id]
       ?s  backend/tests/test_worker_observability.py::test_refresh_failure_marks_job_failed_without_leaking_details  [twin: same 3 kill(s) as backend/tests/test_main.py::test_log_lines_are_structured_json_with_request_id]

UNPROVEN (392)
       ?s  backend/tests/test_appearance_contract.py::test_default_and_payload_validation  [no-signal-in-a-measured-module]
     0.0s  backend/tests/test_appearance_contract.py::test_write_token_rejects_switched_session_before_service  [no-signal-in-a-measured-module]
     0.0s  backend/tests/test_appearance_contract.py::test_appearance_requests_schedule_session_activity  [no-signal-in-a-measured-module]
       ?s  backend/tests/test_compose_service.py::test_compose_never_updates_the_edition_row  [no-signal-in-a-measured-module]
       ?s  backend/tests/test_compose_service.py::test_edition_numbers_are_sequential_and_never_reused  [no-signal-in-a-measured-module]
       ?s  backend/tests/test_compose_service.py::test_concurrent_composes_of_one_profile_do_not_reuse_an_edition_number  [no-signal-in-a-measured-module]
       ?s  backend/tests/test_compose_service.py::test_publication_retry_with_same_request_key_returns_prior_edition  [no-signal-in-a-measured-module]
       ?s  backend/tests/test_compose_service.py::test_concurrent_publishers_with_same_request_key_write_one_issue  [no-signal-in-a-measured-module]
       ?s  backend/tests/test_compose_service.py::test_compose_leaves_next_compose_at_to_the_scheduler  [no-signal-in-a-measured-module]
       ?s  backend/tests/test_compose_service.py::test_the_pool_keeps_live_events_and_excludes_over_ones  [no-signal-in-a-measured-module]
       ?s  backend/tests/test_compose_service.py::test_a_drifted_event_payload_does_not_break_the_pool  [no-signal-in-a-measured-module]
       ?s  backend/tests/test_compose_service.py::test_an_upcoming_event_is_still_selectable_a_week_later  [no-signal-in-a-measured-module]
       ?s  backend/tests/test_curated_compose_db.py::test_a_curated_paper_stores_its_plans_and_its_printed_items  [no-signal-in-a-measured-module]
       ?s  backend/tests/test_curated_compose_db.py::test_the_same_pool_edits_to_the_same_plan_and_draws_the_same_pages  [no-signal-in-a-measured-module]
       ?s  backend/tests/test_curated_compose_db.py::test_a_one_item_pool_composes  [no-signal-in-a-measured-module]
       ?s  backend/tests/test_curated_compose_db.py::test_a_sixty_item_pool_composes  [no-signal-in-a-measured-module]
       ?s  backend/tests/test_curated_compose_db.py::test_an_empty_pool_fails_without_writing_an_edition  [no-signal-in-a-measured-module]
       ?s  backend/tests/test_curated_compose_db.py::test_an_oversized_exhibit_leaves_no_partial_edition  [no-signal-in-a-measured-module]
       ?s  backend/tests/test_curated_compose_db.py::test_a_legacy_paper_stores_no_page_plan  [no-signal-in-a-measured-module]
       ?s  backend/tests/test_curated_compose_db.py::test_an_item_that_cannot_become_facts_is_recorded_not_hidden  [no-signal-in-a-measured-module]
       ?s  backend/tests/test_curated_compose_db.py::test_a_curated_version_without_a_plan_is_refused_before_the_write  [no-signal-in-a-measured-module]
       ?s  backend/tests/test_curated_form_route.py::test_route_refuses_unknown_fact_path  [no-signal-in-a-measured-module]
       ?s  backend/tests/test_curated_form_route.py::test_valid_route_loads  [no-signal-in-a-measured-module]
       ?s  backend/tests/test_curated_v2_cutover.py::test_v1_facts_cannot_claim_source_chrome  [no-signal-in-a-measured-module]
       ?s  backend/tests/test_curated_v2_cutover.py::test_style_fragment_version_conflict_is_not_overwritten  [no-signal-in-a-measured-module]
       ?s  backend/tests/test_curated_v2_cutover.py::test_editor_rejects_v1_pool_without_interpreting_facts_version  [no-signal-in-a-measured-module]
       ?s  backend/tests/test_curated_v2_cutover.py::test_flow_rejects_each_v1_input_before_drawing  [no-signal-in-a-measured-module]
       ?s  backend/tests/test_curated_v2_cutover.py::test_lead_only_composition_rejects_each_v1_input  [no-signal-in-a-measured-module]
       ?s  backend/tests/test_curated_v2_cutover.py::test_curated_binding_matches_all_stored_versions  [no-signal-in-a-measured-module]
       ?s  backend/tests/test_curated_v2_cutover.py::test_facts_versions_accept_only_their_own_edit_kinds  [no-signal-in-a-measured-module]
       ?s  backend/tests/test_curated_v2_cutover.py::test_writer_refuses_mismatched_plan_before_any_insert  [no-signal-in-a-measured-module]
       ?s  backend/tests/test_curated_worker_failure.py::test_real_oversized_exhibit_fails_job_and_rolls_back  [no-signal-in-a-measured-module]
       ?s  backend/tests/test_differential_oracle.py::test_planned_legacy_edition_matches_pg_materialized_edition  [no-signal-in-a-measured-module]
       ?s  backend/tests/test_differential_oracle.py::test_oracle_catches_a_tampered_stored_placement  [no-signal-in-a-measured-module]
       ?s  backend/tests/test_differential_oracle.py::test_planned_curated_edition_matches_pg_materialized_edition  [no-signal-in-a-measured-module]
       ?s  backend/tests/test_differential_oracle.py::test_corpus_day_plan_placements_match_stored_record_derivations  [no-signal-in-a-measured-module]
       ?s  backend/tests/test_dk0164_hand_back_multi_cap_probe.py::test_two_hand_backs_compete_for_one_spare_slot[False]  [no-signal-in-a-measured-module]
       ?s  backend/tests/test_dk0164_hand_back_multi_cap_probe.py::test_two_hand_backs_compete_for_one_spare_slot[True]  [no-signal-in-a-measured-module]
       ?s  backend/tests/test_duplicate_release.py::test_a_duplicate_cut_is_released_when_no_copy_prints  [no-signal-in-a-measured-module]
       ?s  backend/tests/test_duplicate_release.py::test_a_release_that_gains_nothing_is_refused  [no-signal-in-a-measured-module]
  … 352 more (--json has every row)

WHAT IT CANNOT SEE
  promise-level behaviour (accessibility, determinism, copy tone, time/memory) is invisible to a line mutation.
  A row in UNMEASURED is not accused. A row in UNPROVEN is accused of proving nothing for the mutants we generated.
