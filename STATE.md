# STATE — lane/visuals-10x-2

Base `4be8047f5` (`origin/land/final5`); stacked on `lane/visuals-10x-1` @ `448d6a911` (merge
`c9b96b43f`). Worktree `/tmp/wt-vis2`; worklog `evidence/worklogs/lanes/visuals-10x-2.md`.
Study: `harness-local/agent-workflow/records/studies/visuals-10x-2026-12-17.md` (§ Lane 2).
Tests DB for this checkout: `TEST_DATABASE_URL=postgresql://dailytea:dailytea@localhost:5432/dailytea_test_vis2`
(created + migrated to head 42; the shared `dailytea_test` is at 48 and refuses).

## Last thing that worked
- All five brief items implemented with red-first tests (34 owning tests green):
  page-need join point (`after_plan` hook, first editions only, no recompose; identity proved on
  the probe pair: edition_items 81, plan digests, composer_plan and normalized page_plan bytes
  equal); admission before the matte (peak_mb 12000 enforced, deferral with reason/retry clock);
  matte in a child process (fake model + real isnet-anime, no orphans); owed ledger
  (pending/failure/success, retry-after burns no attempt, oldest-first order, address+params key,
  reader-visible `owed_pictures` on the edition detail); review followups (owed_rows/owed_lead
  tests, 8 MB client ceiling + ResponseTooLargeError->refused, per-picture threads measured 1.51x
  facts-equal, study wording, explain-table ruling, worklog numbers, matte.py split).
- Probe instrumentation bugs fixed (by-name `_whole_from`/`measure_owed` rebind), red tests in
  `scripts/tests/test_pictures_probe.py`.

## Final checks at the final commit
- `make verify-changed BASE=4be8047f5`: selected 166 of 834 files, 1 939 passed / 2 failed / 2
  skipped / 303.0 s; both failures reproduce on base `4be8047f5` (`test_source_plugin_add_db::
  test_an_anilist_user_is_added_and_prints_in_the_paper`, `test_source_plugin_add_media_db::
  test_a_google_news_search_is_added_and_its_headlines_print` — live-feed drift).
- `check_sizes --changed 4be8047f5`: 40 files, 0 over budget, 1 over ceiling named debt (census.py
  777 over the 700 hard ceiling at its 929 budget).
- `static_delta --base 4be8047f5`: PASS (0 introduced across ruff/format/pyrefly/sizes).
- seam check `--fail-on-seam --base 4be8047f5`: passed (openapi.json domain `api`; check
  `test_openapi_edition_fields` ran).
- `rederive.py`: green at the final commit (census 96/88, EXPECTED 172, reachable 305, report page
  green, 0 of 4 walls to re-read; walls read green at 90832e335: sabotage 47/47 BITE,
  parameter-proofs 17/17, scenarios 49, parity 76).
- `make tip-audit ARGS=--require-tip`: 69/70, 1 red = the lander's suite receipt, 0 of 4 walls
  STALE.
- `make log-lint`: this lane's log green (34 pre-existing reds unchanged from base).
- Owning tests at the final commit: 162 passed (picture/matte/page-need/probe/openapi/edition-API
  selection with `TEST_DATABASE_URL=…/dailytea_test_vis2`).

## Open question
- None blocking. The pre-plan first-edition slice (8) and the page-need pass (18 here) both pay in
  one run; the brief's sequence keeps both. No merge, no push by this lane.
