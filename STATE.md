# STATE — lane `selftest` (worktree /tmp/wt-selftest, branch lane/selftest)

**DONE and green.** `make selftest` on the clean tree:
`4 instruments · 4 answer · 4 refuse (3 manual) · 1 invoked · 1.7 s`, exit 0. Best of 3: **1.03 s**
(budget 90 s). 27 tests pass (2.4 s). `make explain` → **0 unclassified**. `check_sizes --changed
1084f1eaa` → **0 over budget, 0 over ceiling**. Tree clean at `HEAD` = the census commit.

**Built**: `harness/selftest.toml` (4 `[[instrument]]`, 2 `[[registered]]`, 5 `[[unlanded]]`),
`harness/core/selftest.py`, `harness/tests/test_selftest.py` (27), `make selftest`,
`scripts/explain_targets.py` (declared non-gate row, Provisional).

**Premise corrections, measured.** (1) One of the brief's six instruments is on this base
(`capacity-report`); scorecard/reds/harness-docs live on `land/queue`, session-report and census on
no branch tip → printed as `NOT ON THIS TREE (5)`, exit-neutral. (2) Defect 1 (`—` with exit 0) is
already fixed by `3d4791e55`; its row proves `refuse ✓`. The gate's own first run found a live
defect **in the gate** (setup lake leaking into the invalid run) — fixed, with a test.

**Paths**: claimed 5, used 4, wrote 1 unclaimed (`scripts/explain_targets.py`), left
`harness/README.md` unclaimed — the doc lives in the Makefile comment block, the module docstring
and the manifest header. `docs/testing-visibility.md:530` quotes a census line already stale at
46/23 (now 60/23/36) before this lane: owner's call, not edited.

**Next command**: `make selftest` — or `make selftest ARGS=--only <name>` for one row.
**Open question for the owner**: is `make selftest` a gate (Gate entry) or a report (non-gate)?
`scripts/explain_gates.py` is exactly at its 948-line budget, so a Gate entry needs that file split
first. Ruling + reversal are in `scripts/explain_targets.py` under `target="selftest"` (Provisional).

**Evidence**: `harness-local/agent-workflow/evidence/selftest/proof-*.txt` (green, unregistered,
dash, crash, dirty, timing) and the work log at `evidence/worklogs/lanes/selftest.md`.
