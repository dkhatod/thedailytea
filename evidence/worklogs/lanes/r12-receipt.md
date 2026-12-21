# r12-receipt — work log

Lane `lane/r12-receipt` off `93c3fcc93`, worktree `/private/tmp/wt-r12-receipt`.
Scope: remove the full-suite/suite_green receipt from the local landing floor and landing
obligations; `make verify-changed BASE=<sha>` is the landing gate; `make land-suite` stays an
optional/manual truth run, never blocking push/PR. No push/merge; docs off-limits.

## LOG

```jsonl
{"t": "2026-12-21T03:20:00Z", "stamp": "observed", "why": "lane start"}
{"t": "2026-12-21T03:22:00Z", "stamp": "derived", "cmd": "read brief, landing_obligations.toml, land_obligations.py, land_rows.py, tip_audit.py, land_check.py, verify.yml, Makefile, focused tests", "exit": 0, "why": "recon: receipt was required by ledger rows, tip-audit suite_green, receipt_refusal, and verify.yml push land-suite"}
{"t": "2026-12-21T03:30:00Z", "stamp": "derived", "cmd": "edit ledger: drop lander_steps.land-suite and suite-whole-python/skip-guard-suite/corpus-gated-quality/ci-land-suite rows; land_rows receipt_refusal drops LANDER_INVOKER requirement; tip_audit drops suite_green check; verify.yml land-suite job workflow_dispatch-only", "exit": 0, "why": "local landing gate is verify-changed; no suite_green receipt requirement on local floor/push/PR"}
{"t": "2026-12-21T03:35:00Z", "stamp": "observed", "cmd": "rm evidence/suite_green.json; uv run python evidence/projection/census.py", "exit": 0, "why": "remove stale committed receipt; rederive census (tip-audit checks 98->97 and explain bytes)"}
{"t": "2026-12-21T03:37:00Z", "stamp": "observed", "cmd": "uv run pytest scripts/tests/test_tip_audit.py scripts/tests/test_landing_obligations.py scripts/tests/test_landing_receipt_evidence.py -q -p no:randomly", "exit": 0, "why": "88 passed"}
{"t": "2026-12-21T03:38:00Z", "stamp": "observed", "cmd": "uv run pytest scripts/tests/test_land_check.py scripts/tests/test_land_suite_scope.py scripts/tests/test_suite_green_stdout.py scripts/tests/test_land_floor.py scripts/tests/test_land_check_red.py scripts/tests/test_skip_guard.py -q -p no:randomly", "exit": 0, "why": "61 passed"}
{"t": "2026-12-21T03:39:00Z", "stamp": "observed", "cmd": "uv run pytest harness/tests/test_verify_gate_trim.py harness/tests/test_verify_jobs.py harness/tests/test_verify_jobs_browser.py harness/tests/test_verify_jobs_floor.py harness/tests/test_ci_names_the_size_gate.py harness/tests/test_land_suite_timeout.py harness/tests/test_visibility_agentloop.py -q -p no:randomly", "exit": 0, "why": "38 passed"}
{"t": "2026-12-21T03:40:00Z", "stamp": "observed", "cmd": "uv run pytest scripts/tests/test_explain.py scripts/tests/test_explain_brief.py scripts/tests/test_explain_provenance.py scripts/tests/test_explain_targets.py scripts/tests/test_explain_setup_steps.py scripts/tests/test_static_argv_parity.py -q -p no:randomly", "exit": 0, "why": "81 passed"}
{"t": "2026-12-21T03:41:00Z", "stamp": "observed", "cmd": "uv run pytest harness/tests/test_verification_workflow.py harness/tests/test_visibility_agentloop.py harness/tests/test_nightly_jobs.py scripts/tests/test_land_suite_selection.py scripts/tests/test_landing_receipt_evidence.py scripts/tests/test_suite_green_stdout.py scripts/tests/test_land_check_red.py scripts/tests/test_skip_guard.py -q -p no:randomly", "exit": 0, "why": "102 passed"}
{"t": "2026-12-21T03:42:00Z", "stamp": "observed", "cmd": "make check-sizes-changed BASE=93c3fcc93", "exit": 0, "why": "after trimming docstrings, 12 changed files 0 over budget/ceiling"}
{"t": "2026-12-21T03:43:00Z", "stamp": "observed", "cmd": "uv run python scripts/static_changed.py --base 93c3fcc93", "exit": 0, "why": "ruff/pyrefly/format green on touched python"}
{"t": "2026-12-21T03:44:00Z", "stamp": "observed", "cmd": "uv run python scripts/tip_audit.py --require-tip", "exit": 0, "why": "97/97 checks pass, 0 stale before commit (HEAD unchanged)"}
```

**Wall clock:** 2026-12-21T03:20Z -> 2026-12-21T03:46Z (~26 min)
**Tip at start:** 93c3fcc93  **Tip at end:** lane commit on 93c3fcc93
**Files touched:** harness/landing_obligations.toml, scripts/land_obligations.py, scripts/land_rows.py,
scripts/tip_audit.py, scripts/land_check.py, scripts/explain_gate_lane.py,
scripts/explain_non_gates_lane.py, .github/workflows/verify.yml, Makefile,
scripts/tests/test_tip_audit.py, scripts/tests/test_landing_obligations.py,
scripts/tests/test_landing_receipt_evidence.py, harness/tests/test_verify_gate_trim.py,
harness/tests/test_ci_names_the_size_gate.py, harness/tests/test_verify_jobs.py,
evidence/projection/census.json, delete evidence/suite_green.json, this log.

## 1. Where I started, and why there

The local landing floor and ledger still required a committed full-suite receipt
(`evidence/suite_green.json`) and the ledger had three lander:land-suite rows plus a CI
verify:land-suite row. A stale receipt reddened tip-audit at new tips, and push/PR CI could fail
on the full-suite job. Owner clarified that `make verify-changed BASE=<sha>` is THE landing gate
and no full-suite/receipt requirement may gate local landing or push/PR.

## 2. Decisions and what decided them

- Deleted `suite-whole-python`, `skip-guard-suite`, `corpus-gated-quality` and `ci-land-suite`
  obligation rows; removed `[lander_steps].land-suite`. They are not landing obligations.
- Removed tip-audit's `suite_green` check (six -> five checks) and deleted the stale committed
  receipt; no local floor or tip-audit reads a receipt now.
- Removed `land_rows.receipt_refusal`'s required suite-invoker loop; precheck evidence and the
  general status/summary checks remain. `land_check.run_suite` remains an optional truth run with
  its env-skip and corpus-present-skip refusals intact (no skip hidden).
- verify.yml `land-suite` job is `workflow_dispatch` only (manual/optional truth); push and PR
  skip it. `land-check` keeps its nine structural stages, owner-tests=verify-changed.
- Updated explain catalogue/provenance text and regenerated census pins (98 -> 97 tip-audit
  checks and changed explain byte counts). No timeouts, budgets, skips or baselines widened.

## 3. Dead ends and failures fixed

The first test edits kept synthetic corpus rows while receipt_refusal loaded the real ledger, so
receipt refusal saw unknown obligation ids; tests now assert removed rows are absent and use real
ledger statuses for refusal. Focused runs initially failed the tip-audit count/list and explain
catalogue 'decision' restatement; fixed and re-ran green. `test_land_train_derived_docs.py` was
not used as evidence because its real-train worktree prune exceeded the 110 s shell bound.

## 4. What I could not find / limits

Independent review is still required per the brief. No local or remote full suite was run (optional
truth only; owner note); focused tests, tip-audit, sizes and static checks are the evidence.
Docs were off-limits and were not edited; script docstrings/catalogue text updated instead.

## 10. Tools I did not use, and why

- make land-suite — not_run: optional/nightly truth only; the local landing gate is verify-changed.
- make verdict — not_run: focused contract patch, not a merge verdict.
- make lanes — not_used: isolated worktree.
