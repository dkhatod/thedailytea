# STATE — lane/nightly-reds

**Base:** `origin/land/final5` = `522b01138` (rebased from `941748db6`; the lane was 56 behind at landing).
**Branch:** `lane/nightly-reds`, landed via `lane/land-q41` (merge commit on `land/final5`).

**Next command:** nothing owed; owner may dispatch the next nightly if desired (not run here).

**Pass 2 (16 Dec), rebase onto moved `land/final5` `522b01138`.**

- Rebased the 6 commits onto `522b01138` (base had moved from `941748db6`; 56 commits behind).
  Conflicts: `scripts/tip_stamps.json` (generated, twice) resolved to the base and re-read at the
  merged tip with `make walls-refresh`; `STATE.md` this file. No `EXPECTED` collision:
  `scripts/tests/test_script_cli_imports.py` stays at 169 (this lane adds no `scripts/*.py`).

**Last thing that worked:** `uv run python -m harness.core.selftest --only trial-report` (0.2 s,
exit 0), `--only knob-proofs` (54.2 s, exit 0), `--only measure` (4.8 s, exit 0); vulture ratchet
0 new / 0 removed vs baseline (482/482); ruff check 0, format 0, pyrefly 0; `check_sizes --changed
origin/land/final5` 0 over budget; `make walls-refresh` then `tip-audit --require-tip` exit 0;
`pytest harness/tests/test_nightly_jobs.py harness/tests/test_verification_workflow.py
harness/tests/test_workflow_contexts_are_valid.py harness/tests/test_nightly_lake.py` 45 passed;
`pytest scripts/tests/test_trial_report.py` 19 passed; backend touched-module tests 49 passed.

**Open question:** full `make selftest` on this box is load-flaky at the 90 s budget (load avg
~11); the rows changed here are green alone. Coverage job of run 49819398551 finished red
(`NIGHTLY_COVERAGE_RC: 1`); not diagnosed here.
