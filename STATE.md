# Lane telemetry-drop-legacy-env — state (final)

Branch `lane/telemetry-drop-legacy-env` off `40179f5aa` (`lane/telemetry-followups`; telemetry branches not
merged into `origin/land/final5` at start).

## Done

- Legacy env aliases dropped (owner ruling 16 Dec: no backward compat):
  `backend/app/config_telemetry.py` `AliasChoices("TDT_TELEMETRY_DIR")` only (was line 41: three choices);
  `harness/bin/tdt_test_visibility/lake.py` env fallback reads `TDT_TELEMETRY_DIR` only (was line 441:
  three names); docstrings `backend/app/config_env.py:5`, `backend/app/http_telemetry.py:5`.
- Red-first tests: `backend/tests/test_telemetry_defaults.py::test_env_overrides_and_legacy_names_are_rejected`
  (red at base: alias accepted; green: `TDT_PERFORMANCE_DIR` refused as unknown `TDT_*`, bare
  `PERFORMANCE_DIR` ignored/default, `TDT_TELEMETRY_DIR`/`TDT_TELEMETRY`/`TDT_TELEMETRY_KINDS` work);
  `harness/tests/test_visibility_span_key.py::test_spans_directory_env_fallback_names_only_tdt_telemetry_dir`
  (red at base: lake read the legacy names).
- Tests updated: `backend/tests/test_telemetry_worker_bootstrap.py:17`, `harness/tests/test_dev_worker.py`,
  `scripts/tests/test_config_explain.py:131`, `scripts/tests/test_kit_receipts.py:338,351,367`.
- Docs same commit: design page line 8, `docs/testing-visibility.md:538`, `docs/decisions.md` (history +
  new Confirmed ruling). `.env.example`, `docs/development-setup.md` were already clean.
- Review-named stale refs (`harness/report/test-value.md` nodeid, `test_visibility_routes.py:299`) were
  already fixed at base commit `f13d963d7`.

## Checks (all green at this tree)

- owning tests: 125 passed, 1 skipped (no `TEST_DATABASE_URL`); `test_kit_receipts.py` 13 passed;
  `test_parameter_guards.py` 2 passed.
- `make verify-changed BASE=40179f5aa`: exit 0, static green 10 files, 1907 passed / 804 skipped / 0 failed.
- `check_sizes --changed 40179f5aa`: 0 over budget, 0 over ceiling.
- `static_delta --base 40179f5aa`: PASS, 0 introduced, 0 pre-existing.
- `scripts/rederive.py`: every pin matches this tree (scenarios wall re-read at `ee682653b`, stamps recorded; re-derived again at final `43052b87c`).
- `make tip-audit ARGS=--require-tip`: 65/65 · 0 red · 0 of 4 STALE at `43052b87c`.

## Next command

Nothing in this lane's scope; no merge/push. Handoff: owner may merge `lane/telemetry-drop-legacy-env`.
