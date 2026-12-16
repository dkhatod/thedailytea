# STATE — lane/view-failures

**Next command:** none — rebased onto current `land/final5` (`45e0668f2`), re-derived and
verified; for a follow-up, `git log --oneline land/final5..lane/view-failures` and read
`evidence/worklogs/lanes/view-failures.md` §10.

**Open question:** none. `lane/view-verb` landed on `land/final5` (`bca8fb2f4`), so the old
carry-merge `69b1bf131` is gone; the eight lane commits replay onto `45e0668f2` with no merge
commit (conflicts: `STATE.md`, then the doc and `census.json` at the census re-derive, resolved
by taking the lane's later versions and re-deriving the doc against the new census).

**Last thing that worked:** clean tree at the tip (base `45e0668f2`, verified in a detached
`git coworktree` at the same sha because a second process was running the same tests in this
worktree): `pytest scripts/tests/test_view.py scripts/tests/test_view_failures.py
scripts/tests/test_projection_census.py scripts/tests/test_script_cli_imports.py -q` 50 passed;
`cmp` `view failures --full`/`--map` vs `scripts/escapes.py` byte-identical 7051 B (exit 0);
brief 161 B, `--json` 74 rows; temp-root corrupt-`reds.jsonl` probe: `escapes.py --root tmp`
exit 2 and `view failures` exit 2 in brief/full/json/map; ruff 0, format 0, pyrefly 0 (with the
Makefile's `--project-excludes`); `report.py --check` matches; `walls-refresh` 0 of 4 to
re-read; `tip-audit --require-tip` 60/60, 0 stale, page re-derived to 407 B (the `36bb805d5`
sabotage certificate is red at this base, parity is green; 409 B was the all-green `cc73f6f5d`
reading, 405 B on `ec681a919` when parity was red too); census: `view.py` 316 L, tip-audit
consumers 40, sum 237, `unclassified: 0`.
