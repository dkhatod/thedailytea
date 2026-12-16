# STATE — lane land-q58

Landing `lane/selection-cost-pass2` @ `d738f8433` (14 commits off `b88af8a04`, stacked on
`lane/test-window-receipts`) on top of `origin/land/final5` = `c7178e1f5` (which already carries
`lane/test-window-receipts` from land-q57). Worktree `/tmp/wt-lq58`; branch `lane/land-q58`;
worklog `evidence/worklogs/lanes/land-q58.md`.

## Replay

The 10 `lane/test-window-receipts` commits in the lane were already in the floor (rebased by
land-q57, different shas), so only the 14 selection-cost commits were replayed onto `c7178e1f5`.
Conflicts were derived-only and re-derived at the rebased tip:

- `STATE.md` (per-lane state — this file).
- `evidence/projection/census.json` (95 in universe) and `scripts/reachable_pins.json` (live 302),
  re-derived with `scripts/rederive.py`; `EXPECTED` 169 -> 170 in
  `scripts/tests/test_script_cli_imports.py` because the base gained a script and the lane added
  `scripts/tests_cap.py`.
- `scripts/tests/test_verify_changed_selection.py` (`e973fa0ff` typed fixture) and
  `scripts/tip_stamps.json` (`e973fa0ff`, `02234311d`, `d738f8433` wall re-reads) arrived as empty
  after resolution — the base already carried the typed fixture and the stamps are re-read once at
  the rebased tip by `make walls-refresh`.

## Next command

`make land-suite` once on the clean rebased tree, then `make land-check BASE=c7178e1f5`, then
`tip-audit --require-tip`, merge `--no-ff` into `land/final5`, push, re-verify at the merge sha.
