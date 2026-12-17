# STATE — lane impact-deletion-selects

Branch `lane/impact-deletion-selects` (from `origin/land/final5` = `8ed86c438`), worktree
`/tmp/wt-ids`. Worklog: `evidence/worklogs/lanes/impact-deletion-selects.md`.

## Goal

A commit that deletes a module AND its importers (`scripts/toolbelt_card.py` +
`scripts/tests/test_toolbelt_card.py` + the import lines dropped from surviving tests) must select
the surviving base-tree namers and their closure — not fall back to the whole suite.

## Next command

Commit, `uv run python scripts/rederive.py` at the clean tree, `make verify-changed
BASE=8ed86c438`, `make tip-audit ARGS=--require-tip` (the 1 suite-receipt red is the lander's).

## Last thing that worked

`scripts/impact_deletion.py` (base-tree namers: one `git show` for base `harness.toml` + one
`git cat-file --batch` for candidate texts) + `selector_closure.imports_from_text` + `impact.py`
wiring: `scripts/tests/test_impact_base.py` 17 passed, owning 8-file run 110 passed in 52.75 s.
