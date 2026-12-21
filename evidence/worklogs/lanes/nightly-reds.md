# lane/nightly-reds — fix the real tree reds and CI-env gaps nightly 49819398551 exposed

**Where it started:** `origin/land/final5` = `941748db6` (branch has moved past the run's
`5cb7626ec`). Worktree `/tmp/wt-nlr`.

**What changed**

1. `scripts/trial_report.py` — the import was the one real tree red in `make selftest`. It put
   `harness/bin` on `sys.path` *before* `ROOT`, and only inserted `ROOT` when it was absent; the
   selftest hands every row `PYTHONPATH=<root>`, so the guard skipped the insert and
   `harness/bin/harness.py` (a module named `harness`) shadowed the package →
   `ModuleNotFoundError: No module named 'harness.bin'; 'harness' is not a package`. Fixed to
   `scripts/adoption.py`'s pattern: `ROOT` only, then `from harness.bin...` imports. Also added
   `view` and `escapes` to `TOOLS`: `test_every_harness_target_is_a_tool_or_declared_not_a_tool`
   was red on the base tree for those two newer harness targets (not in the nightly report).
2. `scripts/tests/test_trial_report.py` — new regression test runs the script in a fresh process
   with `PYTHONPATH=<root>` (red: rc=1 before the fix, green after).
3. `vulture` ratchet: deleted write-only `Tables._span_pending` (3 lines) and the orphan
   `EditionWriteRepo.set_next_compose_at` (never called; moved from `editions.py` in the split).
   Whitelisted three proven false positives in `backend/vulture_whitelist.py`:
   `_every_quote_stands_once` (pydantic `@model_validator(mode="after")`, registered in
   `__pydantic_decorators__`), `law_share` and `unstated_air` (test-facing API in
   `backend/tests/page_air.py`; vulture scans `backend/app` only). Removed the two baseline rows
   that went stale/moved (`longread.py 'quotes'`, `editions.py 'set_next_compose_at'`).
   Ratchet: 482 current, 482 baseline, 0 new, 0 removed.
4. `.github/workflows/nightly.yml` (runner env, not the tree):
   - `drills` and `schemathesis`: `PSQL_URL` + `Create disposable test database` step, same as
     `coverage`/verify.yml — the postgres service creates only `POSTGRES_DB=dailytea`, while D4
     and `schemathesis_app provision/app` mint connect through `TEST_DATABASE_URL`
     (`.../dailytea_test`).
   - `guards`: `fetch-depth: 0` (git-history selftest rows) and a `ripgrep` install step (the
     `search-selftest` row shells out to `rg`).
   - `harness/tests/test_nightly_jobs.py` owns these assertions (kept out of
     `test_verification_workflow.py`, which sits at its 782-line budget).
5. `scripts/tip_stamps.json`: knob-proofs wall re-read at the final trial-report tree
   (`scripts/trial_report.py` is one of its 67 inputs).

**What could not be found / deferred:** nothing owner-level for the DB/rg/fetch-depth fixes.
Local `make selftest` full-page is load-flaky on this shared machine (load average ~11; rows
before `measure` consumed the 90 s budget in the last runs); the changed rows pass alone:
`--only trial-report` 0.2 s green, `--only knob-proofs` 54.2 s green, `--only measure` 4.8 s green.

**Coverage from run 49819398551:** finished as `failure` — `Coverage verdict (observed rc)` with
`NIGHTLY_COVERAGE_RC: 1` (backend pytest failed), `NIGHTLY_FRONTEND_COVERAGE_RC: 0`. `scripts-tests`
and `e2e` also failed in that run; not triaged here (out of brief).

**Three lines for the next lane:** the selftest `PYTHONPATH=<root>` shadow is the mechanism to
remember for any `scripts/` file importing `harness.bin`; `test_verification_workflow.py` is at
782/782 lines, put new workflow tests beside it, not in it; the full selftest 90 s budget is
marginal under parallel lanes.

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
{"t": "2026-12-16T10:22:32-05:00", "stamp": "derived", "why": "lane start"}
{"t": null, "stamp": "none", "cmd": "make selftest ARGS='--only trial-report'", "exit": 0, "why": "0.2 s green after the import order fix"}
```
