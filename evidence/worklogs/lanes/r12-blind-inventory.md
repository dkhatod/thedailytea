# r12-blind-inventory — work log

**Wall clock:** 2026-12-21T02:10:00Z → open   **Commands:** 8   **Guarded seconds:** unknown
**Tip at start:** 8d4259bc2   **Tip at end:** see `git log -1`   **Files touched:** 2 (one test, this log)

## LOG

```jsonl
{"t": null, "stamp": "none", "why": "lane start"}
{"t": null, "stamp": "none", "cmd": "read /private/tmp/tdt-ci-vis-50708449828/runs/20261221T013711-e96bd2b0b9/events.jsonl", "exit": 0, "why": "artifact failure payload: test_blind_inventory.py:380 run.calls had TIMEOUT=1169 appended"}
{"t": null, "stamp": "none", "cmd": "TDTOBS_OWNER_TESTS_CAP=1200 uv run pytest scripts/tests/test_blind_inventory.py::test_a_declared_edge_change_is_selected_for_a_writer_and_a_data_file -q", "exit": 1, "why": "red-before reproduced exact CI assertion: 1 failed in 1.39s"}
{"t": null, "stamp": "none", "cmd": "edit scripts/tests/test_blind_inventory.py", "exit": 0, "why": "autouse fixture clears inherited OWNER_TESTS_CAP and isolates VISIBILITY_HOME"}
{"t": null, "stamp": "none", "cmd": "TDTOBS_OWNER_TESTS_CAP=1200 uv run pytest scripts/tests/test_blind_inventory.py::test_a_declared_edge_change_is_selected_for_a_writer_and_a_data_file -q", "exit": 0, "why": "green-after same env: 1 passed in 0.54s"}
{"t": null, "stamp": "none", "cmd": "TDTOBS_OWNER_TESTS_CAP=1200 uv run pytest scripts/tests/test_blind_inventory.py -q", "exit": 0, "why": "whole owner file under cap env: 15 passed in 34.68s"}
{"t": null, "stamp": "none", "cmd": "uv run pytest scripts/tests/test_blind_inventory.py::test_a_declared_edge_change_is_selected_for_a_writer_and_a_data_file -q", "exit": 0, "why": "no-cap baseline after fix: 1 passed in 0.47s"}
{"t": null, "stamp": "none", "cmd": "git commit owned test + worklog", "exit": 0, "why": "branch lane/r12-blind-inventory evidence"}
```

## Reframe + Ambition

**Reframe:** the CI red was not selector or data-edge logic: `land_check` exports
`TDTOBS_OWNER_TESTS_CAP=1200` into the owner-tests child, `verify_changed._selected_timeout` turns
it into `TIMEOUT=<budget>` on the mocked `make tests` argv, and this unit test did not clear that
ambient transport (the three `test_verify_changed*.py` modules already did). **Ambition:** make the
blind-inventory guard honest under land-check's environment without touching production behavior.

## Root cause and fix

- Artifact events (`phase.end` call failure at 247.5s) show line 380 `run.calls` mismatch:
  actual second call was `('make', 'tests', 'FILES=scripts/tests/test_mod.py', 'TIMEOUT=1169')`.
- `scripts/land_check.py` sets `TDTOBS_OWNER_TESTS_CAP` on the owner-tests child
  (`verify_changed.OWNER_TESTS_CAP_ENV`); `_selected_timeout` reads it and appends `TIMEOUT=`.
- `scripts/tests/test_blind_inventory.py` had no fixture clearing it and did not isolate
  `VISIBILITY_HOME` for its one `verify_changed.main` caller. Only that test in the file calls main.
- Fix (owned file only, +7 lines): autouse fixture `_isolate_verify_changed_env` sets
  `VISIBILITY_HOME` to `tmp_path` and deletes `OWNER_TESTS_CAP_ENV`. Production unchanged,
  assertions unchanged.

## TDD red -> green

- Red before: `TDTOBS_OWNER_TESTS_CAP=1200 uv run pytest scripts/tests/test_blind_inventory.py::test_a_declared_edge_change_is_selected_for_a_writer_and_a_data_file -q` → **exit 1**, 1 failed in 1.39s, `TIMEOUT=1169` diff.
- Green after, same command/env: **exit 0**, 1 passed in 0.54s.
- Whole file under cap env: **exit 0**, 15 passed in 34.68s. No-cap exact nodeid: **exit 0**, 1 passed in 0.47s.

## Performance

No perf change: test-only env isolation.

## Cleanup and limits

- No temp/scratch artifacts left in the worktree; no production timeout behavior changed.
- Friction: `land_check`'s private cap env leaked into the selected suite; three verify_changed
  modules were fixed in e676fae11 but this fourth caller was missed → one CI owner-tests red →
  smallest fix is the same autouse env-isolation fixture here (or a shared clear in scripts/tests/conftest.py).

## Exact changed files

- `scripts/tests/test_blind_inventory.py`
- `evidence/worklogs/lanes/r12-blind-inventory.md`

## 10. Tools I did not use, and why

- make verdict — not_run: test-only fix lane, no merge gate.
- make cost — not_needed: no spend decision.
- make lanes — not_used: private worktree, single owned file.
- make explain — not_used: brief and artifact named exact files and nodeid.
