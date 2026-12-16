# Lane telemetry-followups — state (final)

Branch `lane/telemetry-followups` off `ab50e2f81` (`lane/telemetry-default-on`; telemetry branch not merged into
`origin/land/final5` at start).

## As built (5 review followups)

1. `docs/first-edition-performance-telemetry-design.md`: Best-effort and Measured cost are separate bullets.
2. Same doc cost bullet: per-recorder row width stated; API + worker = 86,400 rows/day ≈ 2.80 MiB CSV
   (0.42 MiB Parquet); span counts are 47 scheduled-ingest, 49 compose, 50 first-edition.
3. `harness/tests/test_dev_worker.py` docstring names `<repo>/harness-local/performance`.
4. Stale refs: `harness/report/test-value.md` nodeid -> `test_master_off_writes_nothing`;
   `harness/tests/test_visibility_routes.py` uses `TDT_TELEMETRY_DIR`;
   `backend/tests/test_config_roundtrip.py` derives its six-field alias census from `Settings.model_fields`
   (stays at its 63-line budget).
5. One owner for "is telemetry on": `app/config_telemetry.py::telemetry_on(settings)`; `Settings.telemetry_on`
   delegates to it; `telemetry_boot.start_worker_recorder` and `http_telemetry.enable_if_configured` both call it.
   New tests in `backend/tests/test_telemetry_defaults.py`: agreement matrix on/off × empty/non-empty and
   monkeypatching the shared predicate turns both adapters off.

## Checks

- Owning tests green (35 passed, 1 skipped in the four backend files; dev_worker + visibility_routes green).
- `check-sizes-changed BASE=ab50e2f81`: 0 over budget, 0 over ceiling.
- `verify-static-delta BASE=ab50e2f81`: PASS, 0 new.
- `verify-changed BASE=ab50e2f81`: see report.
- `rederive` + `tip-audit --require-tip` + `walls-refresh` (scenarios wall stale from changed tests): see report.

## Next command

`make walls-refresh` (scenarios wall) after the final commit, then `make tip-audit ARGS=--require-tip`;
commit stamps; no merge/push.
