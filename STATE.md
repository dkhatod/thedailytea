# STATE — lane/landing-obligation-ledger-1

## Done
- c214b7212: landing obligation ledger (`harness/landing_obligations.toml`, 23 rows) +
  `scripts/land_obligations.py` (evaluate PASSED/FAILED/UNKNOWN, report, receipt block,
  receipt_refusal, hermeticity, meta_gate_problems) + wiring in `scripts/land_check.py`
  (`run_checks` report, `run_suite` receipts/refusal, `suite_green` obligations check),
  `scripts/land_rows.py` (`skipped_reasons`, `_summary` moved), `scripts/tests/test_landing_obligations.py`
  (17 tests), LANDING.md section, scripts.toml row + raise (ceiling 211), worklog.
- 4c6fb15cc: pyrefly-visible import fix (static_delta introduced 1 -> 0).
- derived commits: concepts/census/projection/reachable/sizes, scripts inventory x3, context-map,
  report page, tip_stamps (sabotage 74/74 green, parameter-proofs 17/17, scenarios 49 at 3b8a184f5).

## Proof
- verify-changed --base 746ebe584: green, 33 test files, 396 passed / 0 failed / 1 skipped, 451.1 s.
- check_sizes --changed 746ebe584: 0 over budget (land_check 698/700, land_obligations 667/700).
- static_delta --base 746ebe584: PASS; context_map --check green; check_comments --changed: 0 added.
- harness.py check --fail-on-seam --base 746ebe584: exit 0 (no seam touch).
- tip_stamps --signal: 4 walls current. tip-audit --require-tip: 96/97, 0 of 4 walls stale; the one
  red is the suite receipt (stale at f3dab3b70 and predates the obligations block — lander reruns
  `make land-suite`).
- mutation proof: reverting land_check.py to 746ebe584 reds 15 of 17 tests; disabling either orphan
  branch reds its meta-gate test; restored 17 passed.

## Next command (for the lander)
- `make land-suite` at the landed tree to rewrite `evidence/suite_green.json` with `obligations` +
  `hermeticity`; then `uv run python scripts/rederive.py`; then `make tip-audit ARGS=--require-tip`.
- Whole-tree `check_comments` is red at the base (scripts +359, harness +38, evidence +24, other +7)
  and is ledger row `comment-pins-whole-tree` (invoker `lander:comment-pins`), UNKNOWN on every
  report — not an 8th floor stage.
