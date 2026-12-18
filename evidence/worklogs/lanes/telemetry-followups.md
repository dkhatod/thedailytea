# Lane telemetry-followups

## Where I started, and why there

`lane/telemetry-followups` off `ab50e2f81` (`lane/telemetry-default-on`, not yet merged into
`origin/land/final5` when fetched). The five findings of
`harness-local/agent-workflow/reviews/telemetry-default-on.json` read at that base.

## The recon that paid

- Grepping `TDT_PERFORMANCE_DIR`, `unset_performance_dir_writes_nothing` and `telemetry_on`
  found the whole stale-reference class in one pass: the routes test line, the report
  nodeid, the dev-worker docstring and the two adapters re-deriving the predicate.
- Counting spans in `worker.py` before editing the cost bullet: scheduled `_run_ingest` is
  45 source spans + `pictures` + `job` = 47; a compose job is 45 + `refresh` + `compose` +
  `persist` + `job` = 49 (50 for a first edition, which adds `pictures`). The review's
  "~48" was between the two paths; the doc now states each.
- `Settings.model_fields.items()` showed the six `validation_alias` fields, so
  `ALIASED_FIELDS` could be derived instead of hand-listed.

## The recon that did not pay

- Regenerating `harness/report/test-value.md` needs the machine-local kill maps and the
  memory rows; `.cache/tdt-visibility/test-value/` holds only `census.json`, so
  `scripts/test_value.py --report` refuses on `kill-map`. Rebuilding three modules'
  maps costs ~163 s of mutation plus memory shards, so the stale nodeid was corrected in
  place to its renamed test (`test_master_off_writes_nothing`).

## Dead ends and their price

- Adding two fields to `ALIASED_FIELDS` + a guard test grew
  `backend/tests/test_config_roundtrip.py` past its 63-line budget (83 lines), and adding
  `telemetry_on=True` to the worker-bootstrap stub grew that file past 56. Both budgets are
  exact at base. Fixed by deriving the alias census from `Settings.model_fields` (stays 63
  with the same docstring content reflowed) and by moving the one predicate to a module
  function `config_telemetry.telemetry_on(settings)` that the `Settings` property delegates
  to, so the existing `SimpleNamespace` stubs keep working untouched.
- A first shared-predicate test passed `SimpleNamespace(sync_engine=create_engine("sqlite://"))`
  — a sync SQLAlchemy engine has no `sync_engine`; wrapped it in a namespace.
- `http_telemetry.py` was at 194/194 lines; the import cost 2 lines and the deletion of the
  now-duplicate empty-directory check gave back 2, leaving it at 194.

## One deletion I believe in

`http_telemetry.enable_if_configured`'s second `if not directory: return None` — once
`config_telemetry.telemetry_on` owns the empty-directory check, the branch could only be
dead or a second owner.

## What I could not find

- The kill maps / collection cache behind the committed `test-value.md` (see above), and no
  live Postgres/first-edition run (`TEST_DATABASE_URL` absent, same gap the review stated).

## Three lines for the next lane

- Files whose budget equals their line count (`test_config_roundtrip.py` 63, 
  `http_telemetry.py` 194, `test_visibility_routes.py` 399, `test_config.py` 329):
  derive or delete a line; do not raise the budget.
- `scripts/rederive.py` writes `harness/report/report.{md,html}` even while dirty
  and records the transient static numbers; commit first, then re-derive.
- The shared telemetry predicate is `backend/app/config_telemetry.py::telemetry_on`
  (module function); adapters call it through the module attribute so monkeypatching it
  turns both off — that is what the red test asserts.

## Estimates

- `make verify-changed BASE=ab50e2f81` runtime: measured 186.4 s (static 10.8 s + 170.7 s tests,
  175 test files, 1409 passed, 0 failed, 804 skipped).
- `make walls-refresh` for the `scenarios` wall: measured 5.1 s (49 cases, green), evidenced as
  stale because three changed test files are inputs.
- `make tip-audit ARGS=--require-tip`: 65/65 checks, 0 red, 0 of 4 walls STALE, tree clean.

## 10. Tools I did not use, and why

**Recorded after the fact from this log's own commands.** A verb the log never mentions is
marked unknown: the log cannot tell whether that verb was unneeded or simply unrecorded.

- `make find` — `not_known`: this row was derived from the log's own commands after the lane closed
- `make explain` — `not_known`: this row was derived from the log's own commands after the lane closed
- `make cost` — `not_known`: this row was derived from the log's own commands after the lane closed
- `make verdict` — `not_known`: this row was derived from the log's own commands after the lane closed
- `make lanes` — `not_known`: this row was derived from the log's own commands after the lane closed

## LOG

No block was written while the lane ran; the log above is prose. The opening row is stamped
derived from the commit that first added this log, which is a real anchor and not a
remembered clock; the command row is stamped `none` because the log records no clock for it.

```jsonl
{"t": "2026-12-16T14:06:14-05:00", "stamp": "derived", "why": "lane start"}
{"t": null, "stamp": "none", "cmd": "make verify-changed BASE=ab50e2f81", "exit": 0, "why": "runtime measured 186.4 s (static 10.8 s + 170.7 s tests), 175 test files, 1409 passed, 0 failed, 804 skipped"}
```
