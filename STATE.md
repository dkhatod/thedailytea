# STATE — lane/repo-hygiene-pass2

**Lane:** `lane/repo-hygiene-pass2` · base `lane/repo-hygiene` @ `96cc33350` (not yet landed in
`origin/land/final5`; 14 commits ahead).

**What this lane is:** close the one BLOCKER in `reviews/repo-hygiene.json`: the final worklog commit
`96cc33350` added a LOG row naming a test file that matches the `explain` consumer grep, a census
consumer input, so committed `evidence/projection/census.json` is stale (explain 83→84 total, 12→13
records) and
`test_the_committed_census_is_what_the_script_prints_now` exits 1.

**Next command:** commit the prose edits (WORKLOG.md rule line, projection doc §6 numbers, lane
worklog), then `uv run python scripts/rederive.py`, then commit the derived files last.

**Open question:** none blocking.

**Last thing that worked:** reproduced the red at the base tip —
`uv run pytest scripts/tests/test_projection_census.py::test_the_committed_census_is_what_the_script_prints_now -q`
→ 1 failed in 2.55 s; a plain `uv run python evidence/projection/census.py` printout gives
`explain total=84 code=40 docs=11 tests=20 records=13`.
