# STATE — workflow-eval-1

**Lane:** `lane/workflow-eval-1` at /tmp/wt-wfe1 (floor `08386e4eb`).
**Done:** `scripts/workflow_eval.py` (571 lines) + `workflow_eval_evidence.py` (326) + `workflow_eval_page.py` (440) + `workflow_eval_rules.json` (16 thresholds + rot map); tests `scripts/tests/test_workflow_eval.py` (8 tests, red-first); registered in `harness/scripts.toml` (3 rows, 3 raises, ceiling 199), `scripts_inventory.json`, `reachable_pins.json` (live 346); doc `docs/harness/WORKFLOW-EVAL.md` + README index row.
**Next command:** `uv run python scripts/rederive.py` on the clean commit (report/stamps), then commit derived; run the check list (`verify-changed`, `check_sizes --changed`, `static_delta`, seam, `tip-audit --require-tip`, `rederive --check`, log-lint).
**Records (shared):** /Users/dkat/Documents/cs/tea-pgstack/harness-local/agent-workflow/records/workflow-eval/latest.{md,json} + snapshots/2026-12-18.json — re-run `--write --records <shared>` at the FINAL commit because the doc page moves the docs metric.
**Open question:** none blocking; the brief allowed a make target OR the documented command — a make target grew the pinned surface (112 -> 113) and was dropped for `uv run python scripts/workflow_eval.py`.
