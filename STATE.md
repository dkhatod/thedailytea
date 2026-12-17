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

## Next command
Final checks at the final commit: `make verify-changed BASE=4be8047f5`, `check_sizes --changed
4be8047f5`, `static_delta --base 4be8047f5`, seam check, `rederive.py` (census/tip_stamps/report/
walls), `make tip-audit ARGS=--require-tip`, `make log-lint`. Then commit the derived files
(census.json, tip_stamps.json, docs/projection-layer-design.md §6 row/sum, report page).

## Open question
- None blocking. The pre-plan first-edition slice (8) and the page-need pass (18 here) both pay in
  one run; the brief's sequence keeps both.
