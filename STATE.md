# STATE — lane/pr-base-fallback-fit-1

## Done
- Worktree /tmp/wt-pbff1 at floor 8b4a44baa; fresh clone /tmp/pbff1-fresh with uv sync --locked, npm ci, Chromium (cached), disposable migrated Postgres pbff1_test.
- Selection --plan (CI env, 4 workers): python deletion-rung fallback -> make verify-fast; frontend deletion-rung fallback -> make tests-fe (exit 1, nothing else attributable).
- verify_changed --base db5085eb at floor: exit 2 in 6.0 s at static stage (1271 changed python files, 24 ruff errors; 3 format) — suite never starts.
- verify-fast fallback direct: warm-compose 1.6 s, faces-check 2.1 s, static red at 6.1 s (ruff), imports 0.4 s, suite with -x stopped at 213.78 s on pre-existing backend/tests/test_telemetry_defaults.py::test_scheduled_ingest_writes_real_source_and_stage_spans (app.worker.pay_owed_for_paper removed by 4d50990c9) — 3253 passed, 1 failed, 51 skipped before frontend.
- Full not-slow suite without -x running in /tmp/pbff1-fresh (bg job j1-rnmd2d7as) under memguard 6144/2400, 4 workers, CI env; log in shared evidence/pr-base-fallback-fit-1/full-suite.log.

## Next command
Read full-suite result (elapsed, memguard peak, failures), then run make land-check BASE=db5085eb end-to-end in fresh clone, then green-component timings (tests-fe, npm run check, static commands), then lane checks and worklog/STATE commit + rederive.

## Last thing that worked
Worklog draft in evidence/worklogs/lanes/pr-base-fallback-fit-1.md at 2026-12-18T19:58:38Z (worktree, uncommitted).

## Open question
Does the green full-suite (without -x) plus stages fit 900 s and 6144 MB? Partial: 5253/8552 at 392.9 s under host load 24-56 (4 workers on 18 cores).
