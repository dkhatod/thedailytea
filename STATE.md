# STATE — lane `selftest` (worktree /tmp/wt-selftest)

**Premise correction (measured, first 10 min).** The brief says "start with the six that exist".
On `feat/postgres-slices-a-f` @ `27c2b20dc` **one of the six is on disk**: `make capacity-report`
(`harness/core/capacity.py`). `scorecard` lives on `lane/scorecard` @ `8ca79a1c6`; `reds`,
`session-report`, `census`, `harness-docs` have **no make target and no `harness/<name>/` dir** on
this base (`grep -nE '^(scorecard|reds|session-report|census|harness-docs):' Makefile` → 5 misses).
So the manifest registers what is on the tree, and the other five are printed as
`NOT ON THIS TREE (unlanded)` rows with where they live — printed, never silent, exit-neutral,
exactly the shape the brief already allows for an untriggerable refusal.

**Second correction.** Defect 1 of the three (`capacity-report` prints `—` with exit 0) is **already
fixed** on this base: empty lake → `capacity: measured nothing — no receipt row in …` exit 2
(0.09 s). So its row proves `refuse ✓` and the report cites the fixing commit.

**Last thing that worked**: worktree created; claim written for the 5 code paths; red test file.
**Next command**: `cd /tmp/wt-selftest && uv run pytest harness/tests/test_selftest.py -q`
(it must fail: `harness/core/selftest.py` does not exist yet).
**Open question**: none blocking.
