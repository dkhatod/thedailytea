# STATE — lane/landing-obligation-ledger-1-pass2

## Done
- Base `lane/landing-obligation-ledger-1` @ `c00d5e2fa`; worktree `/tmp/wt-lol1p2`.
- 6 review followups closed with red-first tests (worklog:
  `evidence/worklogs/lanes/landing-obligation-ledger-1-pass2.md`):
  1. `land_rows.skipped_reasons` fail-closed (`None`, never `[]`), xfail excluded;
     `suite_report` marks the corpus row UNKNOWN blocking on unreadable/mismatched skip rows.
  2. owned invoker nonzero exit is FAILED/blocking for every `required_when`.
  3. `receipt_refusal` derives from per-row `state`; refuses statusless, tampered, null and
     dropped status entries.
  4. `land_precheck.run_precheck` evaluates/reports its 3 obligation rows.
  5. provenance tests: real SQL lake reader + full `run_suite -> suite_report -> receipt`.
  6. `green` renamed `local_green`, `deferred` list added, refusal says "blocking obligation
     UNKNOWN or FAILED"; LANDING.md updated.

## Proof
- (filled at the tip; commands in the worklog LOG block)

## Next command (for the lander)
- At merge with `lane/corpus-quality-gate-1` (same train): route corpus skip counting through
  `skip_guard.corpus_skipped` / `is_corpus_guard` (one owner; this lane's
  `land_rows.skipped_reasons` + `land_obligations.corpus_skips` are the pre-merge copy).
- `make land-suite` at the landed tree re-earns `evidence/suite_green.json` with the new
  `{local_green, summary, deferred, statuses}` block (old receipts are refused by design).
