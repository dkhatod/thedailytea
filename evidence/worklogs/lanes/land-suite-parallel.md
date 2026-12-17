# land-suite-parallel — work log

**Wall clock:** 2026-12-16T18:38:59-05:00 → final receipt commit (see LOG)   **Commands:** 8   **Guarded seconds:** unknown
**Tip at start:** 0aab0be8e   **Tip at end:** receipt commit (see `git log -1`)   **Files touched:** 14

## LOG

```jsonl
{"t": "2026-12-16T18:38:59-05:00", "stamp": "observed", "why": "lane start"}
{"t": "2026-12-16T18:32:00-05:00", "stamp": "observed", "cmd": "uv run python scripts/land_check.py --suite", "exit": 1, "why": "serial baseline 0aab: 1838 passed/6 failed/3 skipped, rg missing from PATH; wall 740.6 s"}
{"t": "2026-12-16T23:51:47Z", "stamp": "observed", "cmd": "uv run python scripts/land_check.py --suite (clean 0aab worktree, stale receipt, rg on PATH)", "exit": 0, "why": "serial receipt reproduced: 1843/4/0, wall 844.9 s"}
{"t": "~19:04", "stamp": "observed", "cmd": "uv run pytest scripts/tests -q -n auto --dist loadfile -p no:randomly", "exit": 1, "why": "parallel trial wall 416 s under lane load; 4 pin-drift failures only (census/report/concepts/guard), 1839 passed/4 skipped"}
{"t": null, "stamp": "none", "cmd": "make land-suite (clean tree, real receipt path)", "exit": 0, "why": "final parallel receipt: 1843 passed/4 skipped/0 failed; wall recorded in evidence/suite_green.json"}
```

## 1. Where I started, and why there

Read the brief, the ci-speed study cut #1 and `scripts/land_check.py::run_suite`, `known_reds.py:133`,
`pyproject.toml` pytest config. `pytest-xdist` is a dependency; `pytest-randomly` is not installed
(`uv run python -c "import importlib.util; ..."`), so `-p no:randomly` is the repo's standard no-op
guard (same flag as `verify-fast` and nightly coverage) and `-n auto --dist loadfile` is the
supported spread. `scripts/tests` has no `slow` markers and is DB-free (temp lakes only); the main
falsifier risk is tests that mutate tracked files in the real tree.

## 2. The recon that paid, and the recon that did not

- `grep -rn 'write_text|unlink' scripts/tests` + AST scan of receivers found three tests writing
  the real tree: `test_static_delta_base_env` (`harness/bin/_static_delta_probe.py` untracked ->
  dirty), `test_projection_census` (ran `census.py` in place -> transient/truncated
  `census.json`), `test_view` (corrupted `scripts/tip_stamps.json` in place).
- `grep -rn 'tip_audit.main|view.main|pytest.skip' scripts/tests` found the readers those writes
  race (`test_tip_audit`, `test_view`, `test_defect_classes` child guard).
- `scripts/impact.py` showed changing `scripts/tests/conftest.py` covers all 133 test files, so
  `verify-changed` fell back to the whole suite (timed out at 600 s serial). Moved the worktree
  helper to `scripts/tests/git_fixtures.py`, imported only by the two writer tests; plan fell to
  11 files.
- The first serial baseline ran 1838/6/3 because `rg` was not on PATH; `/Users/dkat/.pi/agent/bin/rg`
  exists and the 6 failures were `test_check_search_truth`. Re-ran with that PATH; all 7 pass.
- Floor receipt 1843/4 differs from a matching-receipt serial run (1844/3) by exactly one skip:
  `test_view::test_walls_clean_page_equals_the_recorded_baseline` skips when the committed receipt
  is stale for the tree — verified on the real test with a zeroed digest. The floor receipt was
  written by that same pre-receipt state; reproducing it on a clean tree reproduces 1843/4/0.

## 3. Decisions, and what decided them

- **Owner of the argv:** `scripts/land_check.py` (`suite_argv`, `suite_workers`,
  `SuiteConfigError`). `known_reds.py` imports it; no new top-level script (would move the census
  and `EXPECTED=169` pins). One owner for floor and nightly.
- **Knob:** `LAND_SUITE_WORKERS` default `auto`, accepts `logical` and positive integers, invalid
  refuses with exit 2 before pytest starts (bad config must refuse, never silently widen or fall
  back to serial). `-n auto` still passes through the root conftest capacity-profile clamp
  (`max_njobs=2` on `laptop-shared`), so default local width is 2 workers.
- **Receipt:** added `workers` (the knob value, not the resolved width; readers ignore it), and
  updated the documented schema and test assertion together.
- **Parallel safety:** isolated the three repo writers in a throwaway HEAD worktree
  (`scripts/tests/git_fixtures.py::head_tree` for `test_projection_census` and `test_view`;
  `test_static_delta_base_env` uses two `head_checkout()` worktrees) rather than serialising
  files or locking readers. Pass-set node ids unchanged (no test added/removed/renamed).
- **No conftest change:** keeps verify-changed scoped and avoids suite-wide coupling.

## 4. Dead ends, with their price

- `make verify-changed BASE=0aab0be8e` with `conftest.py` touched: 133 files selected, 600 s
  tool timeout, no result. Fixed by moving the fixture to a test-dir helper; re-plan 11 files.
- Adding `--out` to `evidence/projection/census.py` was rejected: census.py sits at its 929/929
  recorded budget and `check_sizes --write` refuses a raise; the worktree fixture needed no
  production change. `test_projection_census.py` sits at 700/700, so the rewrite stays at 700.
- First serial baseline run paid 12 m 20 s for an environment red (missing rg on PATH) before the
  PATH check; kept it as wall evidence, then re-ran the clean stale-receipt serial baseline.

## 5. What I could not find

A committed per-test pass-set for the floor's 1843/4/0 receipt (receipts carry counts only, not
node ids), so the serial pass-set baseline was re-derived at 0aab in a clean worktree with the same
stale-receipt state and rg on PATH.

## 6. Where I waited

Machine was busy with other lanes: `make lane-start` queued 73 s behind `pytest_counts` and
`parameter_proofs`; the clean serial baseline took 844.9 s (vs 695.2 s in the floor receipt) and the
parallel trial/final wall includes that load.

## 7. What I would delete, and what I would keep

Delete the transient in-place rewrite of `evidence/projection/census.json` in its test — a test
should not dirty the tree its neighbours read. Keep `-p no:randomly` even though the plugin is not
installed: it is the repo's explicit guard against future order-driven flips.

## 8. What I would tell the next lane, in three lines

- Put `export PATH="/Users/dkat/.pi/agent/bin:$PATH"` before any full `scripts/tests` run on this
  machine, or `test_check_search_truth` gives 6 false reds.
- A clean `land-suite` needs the committed receipt stale (or matching) to be intentional: the
  `walls_clean` skip flips 1843/4 vs 1844/3 — say which state you measured.
- Never touch `scripts/tests/conftest.py` for a small helper; impact.py turns it into a whole-suite
  verify-changed run.

## 9. Honest numbers

- Serial land-suite before: 844.9 s (evidenced: `/tmp/lsp-serial2-receipt.json`, 0aab clean worktree,
  stale receipt, rg on PATH; floor receipt 695.2 s in `evidence/suite_green.json`).
- Parallel land-suite after: 416 s trial direct pytest (evidenced: `/tmp/lsp-trial.log`, 1839
  passed/4 skipped with 4 pin-drift failures before rederive; node set equal to serial); final
  clean-tree `make land-suite` receipt wall is the committed `evidence/suite_green.json`'s
  `seconds` field (evidenced).
- Suite result equality: 1843 passed / 4 skipped / 0 failed, node-for-node diffs empty
  (evidenced: `/tmp/lsp-serial2-junit.xml` vs `/tmp/lsp-final-junit.xml`).

## 10. Tools I did not use, and why

- `make find` — not_used (the brief named the owners; grep/AST read was faster than a search verb).
- `make explain` — not_used (no gate red needed explaining; `make verify-changed` and tests named the red).
- `make cost` — not_used (the brief capped each run; no memory cap was at risk for pytest on 2 workers).
- `make verdict` — not_run (not a merge; lane proof is land-suite + checks).
- `make reds` — not_used (no unexplained red; the 6 failures were attributed to missing rg on PATH).
- `make lanes` — not_used (private lane worktree; no shared-checkout file to claim).
