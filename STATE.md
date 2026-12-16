# STATE — lane/view-failures

**Next command:** none — lane complete; for a follow-up, `git show 8bcef99e2 --stat` and read
`evidence/worklogs/lanes/view-failures.md`.

**Open question:** none. `view-verb` was not landed on `land/final5`; this branch merges
`lane/view-verb` (shared commits) and adds `failures`.

**Last thing that worked:** 50 passed on
`pytest scripts/tests/test_view.py scripts/tests/test_view_failures.py scripts/tests/test_projection_census.py scripts/tests/test_script_cli_imports.py -q`;
`cmp` view failures --full vs escapes.py byte-identical (7051 B clean); temp-root corrupt-ledger
probe matched escapes' exit 2 in all four modes; ruff/format/pyrefly 0; report --check rc 0;
walls-refresh 0 of 4; tip-audit 60/60 at 8bcef99e2. The census tip-audit consumer row moved to
37 (docs 2) because STATE.md names it; the §3 view row is 316 L.
