# STATE — lane/landing-obligation-ledger-1-pass2

## Done
- Closed the 6 review followups on `lane/landing-obligation-ledger-1` @ `c00d5e2fa` with
  red-first tests (worklog: `evidence/worklogs/lanes/landing-obligation-ledger-1-pass2.md`):
  1. `land_rows.skipped_reasons` fail-closed (`None`, never `[]`), xfail excluded;
     `suite_report` marks the corpus row UNKNOWN blocking on unreadable/mismatched skip rows.
  2. owned invoker nonzero exit is FAILED/blocking for every `required_when`.
  3. `receipt_refusal` derives from per-row `state`; refuses statusless, tampered, null and
     dropped status entries; statusless fixtures in test_land_check/test_land_suite_scope updated.
  4. `land_precheck.run_precheck` evaluates/reports its 3 obligation rows (PASSED / FAILED); a
     stopped precheck reports only the rows it ran (`partial=True`).
  5. provenance tests: real SQL lake reader + full `run_suite -> suite_report -> receipt`
     (corpus skip blocking; xfail-only green writes the receipt and `suite_green` then OK).
  6. `green` renamed `local_green`, `deferred` list added, refusal says "a green receipt cannot
     carry a blocking obligation UNKNOWN or FAILED"; LANDING.md + ledger header updated.
- Derived: context-map, scripts inventory, report page, parameter-proofs wall stamp.

## Proof
- owning tests: 38 passed in 12.40 s (landing obligations + land_check) and 26 passed, 6
  deselected in 1.38 s (precheck unit cases); 3 real-tree precheck red-stage cases 3 passed in
  44.31 s; baseline 34 passed in 11.22 s.
- red-first / mutation: reverting the 3 source files to c00d5e2fa reds 18 of 33 selected tip
  tests (12 obligation + 5 precheck followup reds + 1 archive artifact); per-fix counts in the
  worklog §9.
- `verify_changed.py --base c00d5e2fa`: **green** · 391 passed, 0 failed, 1 skipped · static
  15.1 s + tests 490.2 s = 509.1 s · 30 of 884 test files · run 20261219T101901-e64ef306a8.
- `verify-static-changed BASE=c00d5e2fa` green (7 changed python files); `static_delta --base
  c00d5e2fa` PASS (0 introduced); `check_sizes --changed` 7 files 0 over (`land_obligations.py`
  696/700, `land_check.py` 698/700 untouched); `check_comments --changed` 0 unmarked; seam 0;
  `context_map --check` green; `rederive` clean; `worklog_lint` 0 red;
  `tip_audit --require-tip` 96/97 (one red: the lander's suite receipt, stale at f3dab3b70;
  0 of 4 walls stale).

## Next command (for the lander)
- At merge with `lane/corpus-quality-gate-1` (same train): route corpus skip counting through
  `skip_guard.corpus_skipped` / `is_corpus_guard` (one owner; `land_rows.skipped_reasons` +
  `land_obligations.corpus_skips` are the pre-merge copy).
- `make land-suite` at the landed tree re-earns `evidence/suite_green.json` with the new
  `{local_green, summary, deferred, statuses}` block (old receipts are refused by design).
- If LANDING.md moves again, `rederive` re-reads the parameter-proofs wall (~66 s).
