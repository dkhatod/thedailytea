# STATE — lane/pr-base-static-green-1

## Done
- `442356672` fix(lane): clear 11 introduced static failures vs PR base — mechanical only:
  - ruff 8: compose.py I001, edition_header.py F401, worker.py F401, test_edition_plan_api.py F401,
    vulture_whitelist.py E501 (16 comment lines wrapped as why markers), land_train.py E501 (3-line reflow),
    test_land_check_workers.py I001, test_skip_guard.py E501 (why marker).
  - format 3: api/v1/editions.py, worker.py, tests/test_impact_base.py.
- `b1bcc59ad` docs(lane): open pr-base-static-green-1 work log.
- `4b4883fa0` chore(lane): refresh stale wall stamps at b1bcc59ad (later superseded by final readings).
- `152a05478` docs(lane): complete work log, STATE and context map.
- `d7bd8d8b1` chore(lane): rederive pins after static fixes — size_budgets.json lowered for editions.py
  452→451, worker.py 506→504, test_edition_plan_api.py 280→279; concepts/scripts inventory refreshed.
- `ae205a2b9` chore(lane): refresh report page from rederive.
- `4589f6374` chore(lane): refresh wall stamps and context map at final tree.
- `e27473df3` chore(lane): sign green sabotage wall at final tree.
- `9573f5461` docs(lane): record final checks, wall stamps and work log.
- `955ec0364` chore(lane): sign green scenarios wall at final docs tree.

## Next command (for the lander)
Land this branch; the suite receipt (evidence/suite_green.json) is yours. Final clean rederive at
`955ec0364`: every pin matches, 0 of 4 walls stale (sabotage green 69/69 at 4589f6374,
parameter-proofs green 17/17 at ae205a2b9, scenarios green 49 at 9573f5461, parity green at 36fe6abfc).
Never merge/push from this lane.

## Open questions / base reds
- `static_delta --base db5085eb36505f8636ada7b316b7a92338adc1e6` → PASS, new 0 (ruff/format/pyrefly/sizes 0).
- `make verify-static-changed BASE=8b4a44baa` green for 10 files; comments 0 unmarked; sizes 0 over; seam
  check exit 0 ("no seam touches detected").
- `make verify-changed BASE=8b4a44baa` static stage green, tests selection red on 14 pre-existing/environmental
  failures in this fresh worktree (worker AsyncMock telemetry, telemetry_defaults, picture_worker_client,
  page_hashes, visibility_vitest_e2e missing frontend/node_modules, curated stories/compositions). Reproduced
  on a separate `8b4a44baa` worktree; default TIMEOUT=600 and MEM cap 4000 MB (guessed, peak 3244/2921 MB)
  bit/timed out on the slow curated phase2 test. Touched tests: 53 passed.
- `make tip-audit ARGS=--require-tip`: 91/92 checks pass; the one red is the suite receipt (lander's).

## Last thing that worked
`uv run python scripts/rederive.py` at clean `955ec0364` → done, 0 of 4 walls stale; rederive clean.
`make log-lint` green; `uv run pytest` touched scripts tests 53 passed in 16.73 s.
