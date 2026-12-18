# STATE — lane ci-green-after-land74-1-pass2

**Status: work log + STATE committed first; derived refresh in progress on branch `lane/ci-green-after-land74-1-pass2` (no merge, no push).**
Base: `origin/land/final5` @ `9c079cb3b`; worktree `/tmp/wt-cig1p2`; brief
`harness-local/agent-workflow/briefs/ci-green-after-land74-1-pass2.md`.

## Next command
`cd /tmp/wt-cig1p2 && uv run python scripts/rederive.py` then commit the derived pins, and on a clean tree re-run
`rederive.py` so `stamps` re-reads the sabotage wall, then commit `scripts/tip_stamps.json`.

## Open question
None: the 3 blockers share one root cause (uncommitted `scripts/tip_stamps.json` after `eff777597` moved
`evidence/projection/census.json`).

## Last thing that worked
Baseline reproduced at `eff777597`: `pytest scripts/tests/test_tip_audit.py` 2 failed / 49 passed; `tip_audit.py
--require-tip` 82/84, 2 red, 1 of 4 walls STALE, tree clean.
