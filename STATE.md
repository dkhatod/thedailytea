# STATE — lane/view-failures

**Next command:** none — rebased onto current `land/final5` (`bc41ce133`), re-derived and
verified; for a follow-up, `git log --oneline land/final5..lane/view-failures` and read
`evidence/worklogs/lanes/view-failures.md` §10.

**Open question:** none. `lane/view-verb` landed on `land/final5` (`bca8fb2f4`), so the old
carry-merge `69b1bf131` is gone; `git rebase origin/land/final5` replayed all 12 lane commits
onto `bc41ce133` with no conflict (verified at `611c42091`; the two follow-ups after the rebase kept `census.py` at its 929-line budget and the doc's measurement-sha mention set to the header sha).

**Last thing that worked:** clean tree at `611c42091` (base `bc41ce133`): `pytest scripts/tests/test_view.py scripts/tests/test_view_failures.py
scripts/tests/test_projection_census.py scripts/tests/test_script_cli_imports.py -q` 50 passed;
`cmp` `view failures --full`/`--map` vs `scripts/escapes.py` byte-identical 7051 B (exit 0);
brief 161 B, `--json` 74 rows; temp-root corrupt-`reds.jsonl` probe: `escapes.py --root tmp`
exit 2 and `view failures` exit 2 in brief/full/json/map; ruff 0, format 0, pyrefly 0 (with the
Makefile's `--project-excludes`); `report.py --check` matches; `walls-refresh` 0 of 4 to
re-read; `tip-audit --require-tip` 60/60, 0 red, 0 stale, page re-derived to **409 B** (measured
with `tip_audit.py | wc -c` on the clean rebased tree; all four walls green, sabotage re-read at
`f2d91820b`; 407 B was the stale red-sabotage reading on `45e0668f2`, 405 B on `ec681a919`); census: `view.py` 316 L, tip-audit
consumers 40, sum 237, `unclassified: 0`.
