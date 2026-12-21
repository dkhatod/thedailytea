# dx-verify-indeterminate-1 — work log

**Wall clock:** ~2026-12-20 21:00 UTC → 2026-12-20 22:25 UTC   **Commands:** 15   **Guarded seconds:** unknown
**Tip at start:** 3e52f1692 (land/land-79 clean tip)   **Tip at end:** branch `lane/dx-verify-indeterminate-1` tip   **Files touched:** 4 code/test files (one new small module) + worklog + derived context map

**Reframe + Ambition.** Reframe: "indeterminate" is not one class — the lake mixes honest incomplete runs, stale throws, and a duplicate-reporter xdist phase bookkeeping artifact while the native report and row set are complete. Ambition: Altitude — stop treating a completed exit-0 observed run as untrusted just because two xdist reporters disagree about one phase; Depth — trace from the lake pair to the exact event-shape condition and keep the controls red; Range skipped (one local invariant). Outside judge: focused pytest fixtures plus the real xdist observer test, with genuinely incomplete, skipped, killed, red, and orphan-end events as falsifiers.

## LOG

```jsonl
{"t": "2026-12-20T21:25:00Z", "stamp": "observed", "why": "lane start"}
{"t": null, "stamp": "none", "cmd": "git coworktree add /private/tmp/wt-indet -b lane/dx-verify-indeterminate-1", "exit": 0, "why": "clean worktree on land/land-79 tip 3e52f1692"}
{"t": null, "stamp": "none", "cmd": "DuckDB lake query: 19 indeterminate verify-changed runs; 13 exit0; 11 have identical nodeid:outcome row sets to a later green run at the same sha", "exit": 0, "why": "copied the three files in the query instead of trusting the plan's summary alone"}
{"t": null, "stamp": "none", "cmd": "rg/read summary.py phase_state, pytest_plugin.py, run_core.py, lake_ingest.py, test_visibility_lake.py", "exit": 0, "why": "phase_state was the only exit0 gate left after issues/report/pass checks"}
{"t": null, "stamp": "none", "cmd": "uv run pytest -q harness/tests/test_observer_indeterminate.py", "exit": 1, "why": "red-first: duplicate-reporter orphan teardown was indeterminate; red control needed exit 1"}
{"t": null, "stamp": "none", "cmd": "git checkout HEAD -- harness/bin/tdt_test_visibility/pytest_plugin.py && uv run pytest -q harness/tests/test_observer_indeterminate.py::test_xdist_master_emits_no_duplicate_phase_reports", "exit": 1, "why": "red-first plugin test: xdist master registered a duplicate phase reporter"}
{"t": null, "stamp": "none", "cmd": "edit summary.py phase_state + pytest_plugin.py master guard; uv run pytest -q harness/tests/test_observer_indeterminate.py", "exit": 0, "why": "10 passed: false-negative green, partial/missing/skip/killed/red/orphan controls remain non-green"}
{"t": null, "stamp": "none", "cmd": "uv run ruff format/check on summary.py pytest_plugin.py test_observer_indeterminate.py", "exit": 0, "why": "format and lint clean; fixed E402/E501 on new test"}
{"t": null, "stamp": "none", "cmd": "uv run pytest -q harness/tests/test_observer_indeterminate.py harness/tests/test_observer.py harness/tests/test_visibility_lake.py harness/tests/test_visibility_skip_reason.py harness/tests/test_visibility_progress.py harness/tests/test_visibility_run_completion.py harness/tests/test_cli_split.py", "exit": 0, "why": "125 passed, 1 skipped (missing-machine signal receipt)"}
{"t": null, "stamp": "none", "cmd": "uv run pytest -q scripts/tests/test_verify_changed.py scripts/tests/test_verify_changed_selection.py scripts/tests/test_verify_changed_cache.py scripts/tests/test_verify_tally.py scripts/tests/test_landing_obligations.py", "exit": 0, "why": "101 passed; selection/cache/skip guard unaffected"}
{"t": null, "stamp": "none", "cmd": "uv run python scripts/check_sizes.py --changed --base 3e52f1692", "exit": 1, "why": "first draft summary.py grew 685 -> 697 past its recorded budget; --write refused growth, so split phase_state"}
{"t": null, "stamp": "none", "cmd": "extract phase_state into phase_pairing.py and rerun check_sizes --changed", "exit": 0, "why": "4 changed files, 0 over budget/ceiling; summary 666, pairing 37, plugin 310, new test 318"}
{"t": null, "stamp": "none", "cmd": "make verify-static-changed BASE=3e52f1692", "exit": 0, "why": "final clean-tree static gate after worklog/derived context map"}
```

## 1. Where I started, and why there
Brief read with studio AGENTS/evaluation/engineering/wind-tunnel, LIVE, verify-repeat plan, verify_changed.py, land_check/observer/lake reporting, scripts tests, and verify_tally/landing obligations. The lake query found the 11 exact row-set pairs; all 11 include `scripts/tests/test_view.py` and a single private-material skip, and every row has setup/call/teardown durations. Raw run dirs were pruned, so the historical event file could not be inspected; the synthetic fixture below reproduces the only event shape that leaves every row complete while `build_summary` says indeterminate.

## 2. The recon that paid, and the recon that did not
Paid: reading `summary.py` showed the complete predicate required `not open_phases`; issue/report/failed/passed/not_run checks ruled out all other exit0 indeterminate causes on the stored rows. Reading `pytest_plugin.py` showed xdist's controller was registering the same VisibilityPlugin as workers, duplicating every test/phase event; the controller has no test execution. Unpaid: attempting to reproduce a race with 130 synthetic xdist iterations (2 and 4 workers, skips, skip-last, pytest_counts) produced 100% green, so the orphan is rare and not timing-reproducible here; raw historical events are gone.

## 3. Decisions, and what decided them
- **Root cause:** duplicate xdist reporters write two copies of each phase; summary pairs each `phase_id` alone, so one reporter's missing/orphan end leaves an open phase even when the same `(nodeid, phase, attempt)` is completed by its peer and the native JUnit report is valid. Evidence: lake rows all have complete phase durations from the peer; synthetic event fixture reproduces exit0 indeterminate -> green; controls prove it is not a blanket bypass of open phases.
- **Fix 1, source:** do not register the observer plugin on the xdist master (`workerinput is None` and `numprocesses` set); only executing workers emit test/phase/outcome events. Reversible one guard; removes half the duplicate events and the xdist-controller race.
- **Fix 2, existing events/lake ingest:** `phase_state` moved to `phase_pairing.py` and closes an orphan `phase.begin` only when a complete begin+end for the same `(nodeid, phase, attempt)` exists in another reporter. Single-reporter partial phases remain open; issue-detection paths stay intact.
- **No cache/selection/exit-code changes:** verify-changed, skip_guard, receipts, verdict trust vocabulary, and cache untouched.

## 4. Dead ends, with their price
Believing the historical 11 must be a directly reproducible xdist race: spent ~130 synthetic observer runs (~4 min) with no failure; stopped once the event-shape invariant and missing raw evidence made certainty impossible. Also tested stale-ingest class-key mismatch from the old main checkout (probe-unittest) but the 11 verify-changed pairs have zero `::Class::` nodeids, so that explanation was rejected.

## 5. What I could not find
Historical raw `events.jsonl` for any of the 11 indeterminate runs (pruned by observer retention). A tool that kept the last N indeterminate event tails, or stored `last_open` in the lake row, would have named the exact orphan phase and reporter. What I can prove: the 11 rows are identical to green, every row has all phase durations, and the new fixture is red before / green after.

## 6. Where I waited
No waits >= 30 s except one 99 s real three-file observer run used to force the test_view skip in the current tree (green, no unmatched phases); focused test suites ran 39 s and 89 s.

## 7. What I would delete, and what I would keep
Delete: duplicate controller event reporting by every xdist run. Keep: `phase_state`'s orphan/duplicate event issue reporting and the single-reporter partial-phase refusal — those are the controls that stop the fix becoming a false-green bypass.

## 8. What I would tell the next lane, in three lines
Run `uv run pytest -q harness/tests/test_observer_indeterminate.py` first; it is the red/green proof plus five controls. Do not relax `open_phases` or `not_run` wholesale — pair the same `(nodeid, phase, attempt)` before calling an orphan bookkeeping noise. Remember lake rows are pruned quickly; inspect raw `events.jsonl` before it is overwritten.

## 9. Honest numbers
- Lake evidence: 19 indeterminate verify-changed runs, 13 exit0, 11 with an identical nodeid:outcome row set to a later green run at the same sha (query over shared lake, read-only; aggregate only).
- Plan's ceiling: exit-0 indeterminate-first extra rows 3,654 / 2.02 h test-worker ms (evidenced by scout plan query, not re-run here). This fix addresses the duplicate-reporter orphan class among those 13; it cannot reclaim the pruned historical events or prove every indeterminate exit0 was that class. No new repeat-hours measurement was possible in this lane; expected saving <= 2.02 h historical ceiling, labelled unproven for production.
- Red -> green: new fixture red exit 1 (2 failed, 6 passed) -> green exit 0 (10 passed, 0.05 s). Plugin test red exit 1 -> green with same file. Focused harness 125 passed/1 skipped (89 s); focused scripts 101 passed (39 s).
- Files: summary.py 685 -> 666 lines; new phase_pairing.py 37 lines (<50 exempt); pytest_plugin.py 316 -> 310 lines; new test 318 lines; check_sizes --changed 4 files, 0 over budget/ceiling.
- Limits: historical event cause is inferred from row-shape + synthetic reproduction, not inspected raw events; duplicate-reporter fix at source prevents future duplicate controller events; if a real worker loses its phase end and has no peer completion, the run remains indeterminate by design.

## 10. Tools I did not use, and why
make explain — not_used; make cost — not_used; make verdict — not_run (private lane, no merge); make lanes — not_used (worktree-only edits); make land-check — not_used (focused scope; no full suite requested).
