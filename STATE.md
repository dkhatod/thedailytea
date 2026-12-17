# STATE — lane selection-record-default

**Branch:** `lane/selection-record-default` (worktree `/tmp/wt-srd`), based on
`origin/land/final5` = `c7178e1f5`. Stacked on `lane/selection-cost-pass2` (`d738f8433`, checked
out of `origin/land/final5` → **not** an ancestor of final5, so merged `--no-ff` here first).

## What this commit is

Merge `--no-ff` of `lane/selection-cost-pass2` into the final5 base. Conflicts were:

- **Core product files the stack evolved** → took the stack lane (theirs): `scripts/verify_changed.py`,
  `harness/bin/tdt_test_visibility/verify_selection.py`, `reports_sql/{_catalogue,__init__}.py`,
  `harness/tests/test_visibility_report_windows.py`, `scripts/tests/test_verify_changed_selection.py`,
  `docs/testing-visibility.md`, `scripts/memguard.sh`, `scripts/sabotage_catalogue_gates.py`.
  Each conflict was the pass1 copy in final5 vs pass1+pass2 in the stack; pass2 is additive.
- **Generated pins** → took theirs pending a re-derive at the merged tree: `docs/concepts.md`,
  `evidence/projection/census.json`, `scripts/reachable_pins.json`, `scripts/tip_stamps.json`.
- `STATE.md` → this file.

## Next command

`uv run python scripts/rederive.py` at the merged tree (dirty), then commit the re-derived pins,
then the lane's own product work (see `harness-local/agent-workflow/briefs/selection-record-default.md`).

## Last thing that worked

The `--no-ff` merge of the stack lane resolved cleanly for all 14 conflicted files (9 to theirs,
4 generated to theirs-pending-rederive, STATE.md hand-written).
