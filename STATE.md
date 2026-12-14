# STATE — lane `selftest` (worktree /tmp/wt-selftest)

**Premise correction (measured).** The brief says "start with the six that exist". On
`feat/postgres-slices-a-f` @ `27c2b20dc` **one of the six is on disk**: `make capacity-report`.
`scorecard` lives on `land/queue` + `lane/scorecard`; `reds` and `harness-docs` on `land/queue`;
`session-report` and `census` have **no make target on any of 60 local branch tips**. So the
manifest registers what is on the tree and prints the other five as `NOT ON THIS TREE (unlanded)`
rows with where they live — printed, never silent, exit-neutral, the shape the brief already allows
for an untriggerable refusal.

**Second correction.** Defect 1 (`capacity-report` prints `—` with exit 0) is **already fixed** on
this base: an empty lake gives `capacity: measured nothing — no receipt row in …` exit 2 in 0.09 s
(the guard landed in `3d4791e55`). Its row proves `refuse ✓`, and the gate's own first run found a
*different* live defect — **in the gate itself**: the valid row's `setup` provisioned a lake that
the invalid run then read, so the refusal was answered by the fixture. Fixed in `run_row` (each
input gets its own lake) with `test_a_setup_that_provisions_the_answer_cannot_answer_the_refusal`.

**Built**: `harness/selftest.toml` (4 instrument rows, 2 `[[registered]]`, 5 `[[unlanded]]`),
`harness/core/selftest.py`, `harness/tests/test_selftest.py` (27 tests), `make selftest`,
`selftest` in `scripts/explain_gates.py` (so the census stays 0 unclassified).

**Last thing that worked**: `uv run pytest harness/tests/test_selftest.py -q` → 27 passed;
`uv run python -m harness.core.selftest --allow-dirty` → 4 instruments · 4 answer · 4 refuse ·
2.1 s, exit 0.

**Next command**: `make selftest` on a clean tree (commit first: exit 2 is correct on a dirty one).

**Unclaimed path (changelog §17)**: `harness/README.md` — the doc lives in the Makefile comment
block, the module docstring and the manifest's own header instead. Also unclaimed:
`docs/testing-visibility.md` still quotes an illustrative census (`57 make targets · 23 with an
entry`) that was already stale at 46/23 before this lane added a target and a gate entry.
