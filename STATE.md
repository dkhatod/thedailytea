# STATE — lane selection-record-default

**Branch:** `lane/selection-record-default` (worktree `/tmp/wt-srd`), based on
`origin/land/final5` = `c7178e1f5`, with `lane/selection-cost-pass2` (`d738f8433`) merged `--no-ff`
first (it was not in final5 — the brief's Stack line). Worklog:
`evidence/worklogs/lanes/selection-record-default.md`.

## What exists

- **Shadow selection recorded every run, default on** (`verify_selection.record_shadow` called from
  `verify_changed._record_shadow`): `selector.select_tests` nodeids + its own post-fallback mode
  (`coverage`/`fallback`/`all`) at the tree's `head_sha`, under a `sel-…` selection id (PK
  `(run_id, pr)` reserves the observed run's key for the file-level row; escape scoring joins on
  `created_at`/`head_sha`). This lights the escape loop's denominator on every lane/PR, not only at
  the landing.
- **Followups 2/3/4 fixed at the owner:** run id joins only when the lake holds its `runs` row;
  bounded retry on DuckDB write-lock contention; a fallback row stores `selected_nodeids=[]`.
- **Lines + posture:** `selection recorded · run <id> · …`,
  `shadow selection recorded · mode <m> · <n> nodeid(s) · selection id <id>`,
  `selection NOT recorded: <reason>` / `shadow selection NOT recorded: <reason>` — never changes
  the exit code.
- **Docs:** `docs/testing-visibility.md` §2 + `selection_runs` row + escape-scoring limit.
- **Tests:** `scripts/tests/test_verify_changed_selection.py` 11 passed (red commit `3785b6b09`).

## Next command

`make tip-audit ARGS=--require-tip` after `make land-suite` on a clean tree writes
`evidence/suite_green.json` and the receipt is committed alone.

## Last thing that worked

`make verify-changed BASE=c7178e1f5` green (1359 passed, 0 failed, 1 skipped, 537 s), both
selection rows landed in the temp lake, `report selection-cost` measured, `check_sizes --changed`
0 over budget, `static_delta` PASS, rederive + walls green (sabotage 43/43, parity 76).
