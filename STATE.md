# STATE — workflow-eval-1 (FINAL)

**Lane:** `lane/workflow-eval-1` at /tmp/wt-wfe1, floor `08386e4eb`; final commit below.
**Shipped:** `scripts/workflow_eval.py` (575) + `workflow_eval_evidence.py` (326) + `workflow_eval_page.py` (442) + `workflow_eval_rules.json`; `scripts/tests/test_workflow_eval.py` (8 tests, red-first); registered in `harness/scripts.toml` (3 rows, 3 raises, ceiling 199), `scripts_inventory.json`, `reachable_pins.json` (live 346), `harness/harness.toml` data edge; doc `docs/harness/WORKFLOW-EVAL.md` + README row; census 100.
**Records (SHARED):** /Users/dkat/Documents/cs/tea-pgstack/harness-local/agent-workflow/records/workflow-eval/latest.{md,json} + snapshots/2026-12-18.json — `--check` green twice at the final commit.
**Verified:** verify-changed BASE=08386e4eb green (64 passed, 1 skipped, 7 files, 193.2 s); static_delta PASS; check_sizes --changed 0 over; seam 0; rederive "every pin matches this tree" (all four walls re-read green at ce80a9d44); tip-audit --require-tip 86/87 (1 red = the lander's suite receipt); log-lint own green.
**Next command (for a successor):** none — read `latest.md` and the worklog's §6. A make target would grow the pinned surface; any new scripts/*.py needs a `[[visibility.data_edges]]` row or it reds the sabotage baseline, and a page-named helper must not define `render_*` or the census asks for a hand class.
