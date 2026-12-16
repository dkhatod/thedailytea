# Lane telemetry-drop-legacy-env — state

Branch `lane/telemetry-drop-legacy-env` off `40179f5aa` (`lane/telemetry-followups`; telemetry branches not
merged into `origin/land/final5` at start).

## What exists (first commit)

- Dropped the legacy env aliases for the telemetry directory (owner ruling 16 Dec: no backward compat):
  `backend/app/config_telemetry.py` `AliasChoices("TDT_TELEMETRY_DIR")` only; `harness/bin/tdt_test_visibility/lake.py`
  env fallback reads `TDT_TELEMETRY_DIR` only; docstrings in `config_env.py` / `http_telemetry.py` no longer
  name a legacy alias.
- Tests red-first: `backend/tests/test_telemetry_defaults.py::test_env_overrides_and_legacy_names_are_rejected`
  (red at base: alias accepted; green: `TDT_PERFORMANCE_DIR` refused as unknown `TDT_*`, bare `PERFORMANCE_DIR`
  ignored) and `harness/tests/test_visibility_span_key.py::test_spans_directory_env_fallback_names_only_tdt_telemetry_dir`
  (was failing at base because lake read the legacy names).
- Other tests updated: `backend/tests/test_telemetry_worker_bootstrap.py`, `harness/tests/test_dev_worker.py`,
  `scripts/tests/test_config_explain.py`, `scripts/tests/test_kit_receipts.py`.
- Docs same commit: design page, `docs/testing-visibility.md`, `docs/decisions.md` (history + new confirmed
  ruling); `.env.example` and `docs/development-setup.md` were already clean (`TDT_TELEMETRY_DIR` only).
- `harness/report/test-value.md` removed nodeid and `test_visibility_routes.py:299` were already fixed at base
  (commit `f13d963d7`, one before the base sha).

## Next command

`make verify-changed BASE=40179f5aa`, `static_delta --base 40179f5aa`, `scripts/rederive.py`,
`make tip-audit ARGS=--require-tip`; then the worklog `evidence/worklogs/lanes/telemetry-drop-legacy-env.md`.

## Open question

None. Tests green: 125 passed, 1 skipped (no TEST_DATABASE_URL); `test_kit_receipts.py` 13 passed.
`check_sizes.py --changed 40179f5aa`: 0 over budget, 0 over ceiling.
