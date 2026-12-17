# STATE — lane obligations-spike-pass2

Lane `lane/obligations-spike-pass2` @ base `lane/obligations-spike` = `0c5dacf0d`; worktree `/tmp/wt-obl2`.
Brief: `harness-local/agent-workflow/briefs/obligations-spike-pass2.md`; review: `harness-local/agent-workflow/reviews/obligations-spike.json`.
Worklog: `evidence/worklogs/lanes/obligations-spike-pass2.md`; study (untracked, shared records dir):
`harness-local/agent-workflow/records/studies/obligations-spike-2026-12-17.md`.

## What exists

- Red tests added to `scripts/tests/test_obligations_check.py` (9 failing before the fix): real-file
  `--freeze --version 2` / refusal byte-unchanged / `--verify-witnesses` after rewrite, sha-line
  trailing whitespace digest coverage + preservation, and a shipped `applies_to` inputs matrix.

## Next command

Fix `_rewrite_version` (line-anchored `^\[frozen\]`), `SHA_LINE` trailing whitespace, widen
`applies_to` in `harness/obligations.toml`, then `--freeze --version 2`.

## Last thing that worked

`uv run pytest scripts/tests/test_obligations_check.py -q` → 22 passed, 9 failed (the new reds).
