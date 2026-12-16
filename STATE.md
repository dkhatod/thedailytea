# STATE — lane/view-failures

**Base:** `941748db6` (`origin/land/final5`, after `lane/followups-1` and `lane/followups-2`).
**HEAD:** see `git log -1`. **Unpushed.**

**Next command:** merge this lane into `land/final5`, then re-run `make tip-audit ARGS=--require-tip`
at the merge commit (the stamps name a commit).

**What changed in this rebase (16 Dec).** All 15 lane commits replayed onto `941748db6`; the
`STATE.md`, `docs/projection-layer-design.md` and `evidence/projection/census.json` conflicts were
reconciled on the merged tree rather than keeping either side's stale numbers:

- `docs/projection-layer-design.md`: `tip-audit` consumer row is `41 | 24 | 3 | 10 | 4` and the
  sum line `80 + 74 + 41 + 43 = 238`; the matching-line parenthetical re-measured on the merged
  tree: 10 test files, 196 matching lines (`test_tip_audit.py` 88, `test_tip_stamps.py` 50,
  `test_tip_inputs.py` 27, `test_view.py` 19, six smaller files 12).
- `evidence/projection/census.json` re-derived with `uv run python scripts/rederive.py` on the
  merged tree: `tip-audit` consumers 41 (code 24, docs 3, tests 10, records 4), `unclassified: 0`.
- `scripts/tests/test_projection_census.py` 10 passed before the walls refresh.

**Last thing that worked (pre-merge, rebased tree):** `pytest scripts/tests/test_view.py
scripts/tests/test_view_failures.py scripts/tests/test_projection_census.py
scripts/tests/test_script_cli_imports.py -q` 49 passed, 1 skipped (the clean-read baseline skips
on a dirty tree); a clean-tree run is required for the 50-passed figure. `view.py` 316 L,
`escapes.py` targets `escapes,view`, `tip-audit` baseline 409 B pending the clean-tree refresh.
