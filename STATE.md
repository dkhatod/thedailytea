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

- Owning tests: 35 passed, 1 skipped in the four backend files; dev_worker + visibility_routes green;
  `harness/tests/test_visibility_routes.py` + `scripts/tests/test_config_explain.py`
  + `scripts/tests/test_kit_receipts.py` = 44 passed.
- `make verify-changed BASE=ab50e2f81`: green, static 10.8 s + tests 170.7 s = 186.4 s,
  175 file(s) selected, 1409 passed, 0 failed, 804 skipped.
- `make check-sizes-changed BASE=ab50e2f81`: 0 over budget, 0 over ceiling.
- `make verify-static-delta BASE=ab50e2f81`: PASS, 0 new.
- `scripts/rederive.py`: every pin matches (census/scripts/reachable/report unchanged at final commit).
- `make walls-refresh`: scenarios wall re-read (49 cases, green in 5.1 s) and recorded at 0bb0bac5a.
- `make tip-audit ARGS=--require-tip`: 65/65 checks pass, 0 red, 0 of 4 walls STALE, tree clean at faf358b33.

## Next command

Nothing in this lane's scope; no merge/push. Handoff: owner may merge `lane/telemetry-followups`.
