# STATE — lane/view-failures

**Next command:** none — rebased onto current `land/final5` (`ec681a919`), re-derived and
verified; for a follow-up, `git log --oneline land/final5..lane/view-failures` and read
`evidence/worklogs/lanes/view-failures.md` §10.

**Open question:** none. `lane/view-verb` landed on `land/final5` (`bca8fb2f4`), so the old
carry-merge `69b1bf131` is gone and the five commits replay cleanly onto `ec681a919`.

**Last thing that worked:** clean tree at `9748cbd90` (base `ec681a919`):
`pytest scripts/tests/test_view.py scripts/tests/test_view_failures.py scripts/tests/test_projection_census.py scripts/tests/test_script_cli_imports.py -q`
50 passed; `cmp` `view failures --full`/`--map` vs `scripts/escapes.py` byte-identical 7051 B
(exit 0); brief 161 B, `--json` 74 rows; temp-root corrupt-`reds.jsonl` probe: `escapes.py --root
tmp` exit 2 and `view failures` exit 2 in brief/full/json/map; ruff 0, format 0, pyrefly 0 (with
the Makefile's `--project-excludes`); `report.py --check` matches; `walls-refresh` 0 of 4 to
re-read; `tip-audit --require-tip` 60/60, 0 stale, page re-derived to 405 B (sabotage and parity
certificates red at `36bb805d5`; 409 B was the all-green `cc73f6f5d` reading). `check_sizes
--changed land/final5`: 4 changed files, 0 over budget/ceiling, exit 1 only from the 1 unmeasured
file (`evidence/projection/census.py`, outside every scope).
