# STATE — lane/landing-obligation-ledger-1

## Done
- c214b7212: the landing obligation ledger `harness/landing_obligations.toml` (23 rows) +
  `scripts/land_obligations.py` (load, PASSED/FAILED/UNKNOWN evaluate, report, receipt block,
  receipt_refusal, hermeticity, meta_gate_problems) wired into `scripts/land_check.py`
  (`run_checks` prints per-obligation lines + blocking exit; `run_suite` writes `obligations` +
  `hermeticity` into `evidence/suite_green.json` and refuses with no receipt when blocking;
  `suite_green` refuses a receipt with no obligations block or a blocking UNKNOWN/FAILED),
  `scripts/land_rows.py` (`skipped_reasons`, `_summary` moved for the 700-line ceiling),
  `scripts/tests/test_landing_obligations.py` (17 tests incl. fake orphan catalogue gate, fake
  orphan workflow gate script, ghost invoker, corpus skip blocking, receipt refusal),
  `docs/harness/LANDING.md` new section "The landing obligation ledger (rot #20)",
  `harness/scripts.toml` row + raise, ceiling 210 -> 211, worklog.
- chore(derive) x2: sizes/concepts/census/projection quotes/reachable/scripts inventory re-derived.

## Proof
- pytest scripts/tests/test_landing_obligations.py scripts/tests/test_land_check.py: 31 passed.
- meta_gate_problems(load()) == [] on the seeded ledger; fake orphan gate ids red by name.
- check_sizes --changed 746ebe584: 0 over budget (land_check 698/700, land_obligations 667/700).
- scripts_inventory --gate: 211 top-level scripts, ceiling 211 holds, inventory current.
- worklog_lint: 0 red on landing-obligation-ledger-1.md.

## Next command (for the lander)
- Re-run `uv run python scripts/rederive.py` (report page + wall stamps skipped while STATE.md was
  modified — tracked on this branch), then `uv run python scripts/context_map.py --write`, then
  `make land-suite` on the landed tree to rewrite `evidence/suite_green.json` with the
  `obligations` + `hermeticity` blocks (the 746ebe584 receipt has neither, so tip-audit's
  `suite_green` refuses it until that run).
- Open question: whole-tree `check_comments` is red at the base (scripts +359, harness +38,
  evidence +24, other +7); it is ledger row `comment-pins-whole-tree` with invoker
  `lander:comment-pins`, UNKNOWN on every report — not an 8th land-check stage (would red the floor
  for every lane).
