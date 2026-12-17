# STATE — lane impact-deletion-selects

Branch `lane/impact-deletion-selects` (from `origin/land/final5` = `8ed86c438`), worktree
`/tmp/wt-ids`. Worklog: `evidence/worklogs/lanes/impact-deletion-selects.md`.

## Goal

A commit that deletes a module AND its importers (`scripts/toolbelt_card.py` +
`scripts/tests/test_toolbelt_card.py` + the import lines dropped from surviving tests) must select
the surviving base-tree namers and their closure — not fall back to the whole suite.

## Next command

Write `scripts/impact_deletion.py` (base-tree namers via one `git show` for base `harness.toml`
+ one `git cat-file --batch` for candidate texts), add `imports_from_text` to
`selector_closure.py`, wire into `scripts/impact.py::select` (keep `impact.py` at 689 lines so
`evidence/projection/census.json` + `docs/projection-layer-design.md` stay pinned), then
`uv run pytest scripts/tests/test_impact_base.py -q`.

## Last thing that worked

Red tests written in `scripts/tests/test_impact_base.py` (tests a–g): 3 red
(`…dropped_the_import…`, `…does_not_widen…`, `…surviving_helper…`), 14 green at base.
