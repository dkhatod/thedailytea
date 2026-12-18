# STATE — lane/pr-base-static-green-1

## Done
- `442356672` fix(lane): clear 11 introduced static failures vs PR base — mechanical only:
  - ruff 8: compose.py I001, edition_header.py F401, worker.py F401, test_edition_plan_api.py F401,
    vulture_whitelist.py E501 (16 comment lines wrapped as why markers), land_train.py E501 (3-line reflow),
    test_land_check_workers.py I001, test_skip_guard.py E501 (why marker).
  - format 3: api/v1/editions.py, worker.py, tests/test_impact_base.py.
- `b1bcc59ad` docs(lane): open pr-base-static-green-1 work log.
- `4b4883fa0` chore(lane): refresh stale wall stamps at b1bcc59ad — sabotage red 66/69 (3 BASELINE RED),
  scenarios green 49; both read and signed.

## Next command (for the lander)
Run `uv run python scripts/rederive.py` at the final clean commit (size_budgets.json must lower for the
three line-removing files; context-map written after worklog/STATE). Then land this branch; the suite receipt
(evidence/suite_green.json) is yours. Never merge/push from this lane.

## Open questions / base reds
- `make verify-changed BASE=8b4a44baa` static stage green; tests selection was red on 14 before rederive:
  one `test_size_pins` (will clear when rederive lowers pins), the rest pre-existing/environmental in a fresh
  worktree at 8b4a44baa (worker AsyncMock telemetry tests, telemetry_defaults, picture_worker_client,
  page_hashes, visibility_vitest_e2e missing frontend/node_modules; curated stories/compositions pass alone).
- `make verify-changed` MEM default cap 4000 MB was guessed; peak 3244 MB, no kill.

## Last thing that worked
`static_delta --base db5085eb36505f8636ada7b316b7a92338adc1e6` → PASS new 0; `verify-static-delta
BASE=8b4a44baa` → 8 ruff + 3 format fixed, new 0; `verify-static-changed BASE=8b4a44baa` → green for
10 files. Context-map pending final write; rederive pending final commit.
