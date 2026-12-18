# STATE — lane/ci-green-after-land76-1-pass2 (land75 fold onto land76)

## Outcome
- Folded all 8 unique live fixes of lane/ci-green-after-land75-1 @ e839824cc onto lane/ci-green-after-land76-1 @ 940c0568b (floor 3b048f13b): Chromium step + test_verify_jobs_browser + explain row + docs; evidence-namespace leak (lanes_claims/life_sources from scripts import evidence, census cleanup, test_lanes/test_life guards, pyrefly rows dropped); telemetry scope in-place headers + test; capacity environ={} + tests; four ghost allowlist rows removed + unmeasured test; engine-regenerated fixtures + reader_plan/wire-identity tests; formroute_seam/desk_source; test_view 180 s. Dropped duplicates (observer native.py, edition_reel guards, flow/cut_tables rename, check_examples/receipt_lane timing, walls/derived churn, fe537e5e1 code move).
- Import-linter: kept branch76's pyproject; Contracts: 14 kept, 0 broken (worktree + fresh clone).
- Also fixed 3 pre-existing floor reds: stale app.worker.pay_owed_for_paper stubs -> app.worker.pay_background.
- why-markers kept under 100 chars for ruff (a66254e52); verify-static-changed BASE=940c0568b green (18 files).
- Derived at final tip 4e2c075e4: rederive clean; walls recorded sabotage + parameter-proofs at 69abf3c1c (sabotage 68/68 331.2 s, parameter-proofs 17/17 115.2 s), scenarios at 3a4f0653a, parity at 2af81a331; tip-audit --require-tip 90/91, only the lander's suite receipt stale, 0 of 4 walls STALE.
- Fresh-clone proofs: at 94c25f01d migration graph 2 passed, lint-imports 14/0, vitest 1671/173 files, smoke 12 passed, log-lint 0 red, folded tests 251 passed/1 skipped (287.66 s); rechecked at final tip below.

## Open (reported, not fixed)
- 7 pre-existing backend reds at clean 940c0568b in a fresh clone: test_source_plugin_add_db (1), test_source_plugin_add_media_db (1), test_picture_worker_client (1), test_worker_compose_telemetry (4). They keep verify-changed BASE=940c0568b red on its tests stage.
- verify-changed BASE=3b048f13b still selects 316 files (earlier flow rename) and hits the 600 s / 4000 MB cap.
- lander must run make land-suite at merge tip (evidence/suite_green.json stale).

## Next command
- review (ci-green-after-land76-1-pass2); no merge/push from this lane.
