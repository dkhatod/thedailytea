# STATE — lane/landing-obligation-ledger-1-pass3

## Done
- Closed the 3 pass2 review followups on `lane/landing-obligation-ledger-1-pass2` @ `d6d7e341c`
  with red-first tests (worklog: `evidence/worklogs/lanes/landing-obligation-ledger-1-pass3.md`):
  1. `land_rows.receipt_refusal` ignores per-status `blocking`/`summary` flags and derives
     required rows from the ledger + tree context: every required `lander:land-suite` row
     (`always`, `corpus` when corpus present) and every `land-precheck:*` row must be PASSED;
     zero-PASSED receipts, `{UNKNOWN, blocking:false}` probes (including lander rows) and
     dropped/null/tampered entries are refused; deferred other-invoker UNKNOWN rows are allowed
     only when those local rows PASS. Fixtures in `test_land_check.py` and
     `test_land_suite_scope.py` now use realistic landed-suite PASSED rows + precheck evidence.
  2. Precheck persistence: `land_precheck.run_precheck` -> `land_obligations.report(record=True)`
     -> `land_rows.write_precheck` writes `evidence/precheck_obligations.json` (writer
     `scripts/land_precheck.py`, obligations block + content `digest`, `sha`, `when`);
     `land_rows.read_precheck`/`merge_precheck` reads it in `suite_report` and
     `receipt_refusal` (`land_check.tree_digest` excludes the receipt and artifact lines).
     Missing, stale (digest mismatch), unreadable, non-writer or row-incomplete artifacts are
     refused naming the `land-precheck:<stage>` invoker; stopped prechecks persist only the rows
     they ran.
  3. Corpus skip routing: `land_rows.skipped_rows` is fail-closed `None` and excludes xfail;
     `land_obligations.corpus_skips` routes rows through `skip_guard.corpus_skipped(rows,
     markers)` with the ledger's `skip_markers` (so `open corpus` never counts). `skip_guard.py`
     adds `CORPUS_RE`, `is_corpus_guard`, `corpus_skipped(rows, markers=None)`. Merge steps and
     exact trial-merge conflicts are in `docs/harness/LANDING.md`: 18 conflicts vs
     `lane/corpus-quality-gate-1` (`28862f65`; adds `land_rows.py`, `skip_guard.py`,
     `test_skip_guard.py`, `test_land_check.py`, `test_land_suite_scope.py`, `LANDING.md`;
     census auto-merges after final rederive) and 15 vs `land/land-79` (`03e32b06a`; includes
     `land_check.py`, `harness/scripts.toml`, derived; not `land_rows.py`).
- Split new tests into `scripts/tests/test_landing_receipt_evidence.py` (248 lines) to keep
  `test_landing_obligations.py` under the 700-line ceiling; updated fixture repos in
  `test_land_check_red.py` and `test_land_suite_selection.py` with precheck evidence.
- Derived refreshed: context-map, concepts, scripts inventory, census, projection quotes, size
  pins, report page, wall stamps (sabotage 74/74 green, parameter-proofs 17/17 green, scenarios
  49 cases green, parity 11.2 s green).

## Proof
- Owning tests: **62 passed** (test_landing_obligations, test_landing_receipt_evidence,
  test_land_check, test_land_suite_scope, test_skip_guard); precheck unit cases 25 passed,
  7 deselected; full precheck file green inside `verify_changed` (depth case 1 passed in 46.00 s
  after rederive).
- Red-first: 7 new tests failed on the pass2 source (7 failed).
- Mutation proofs: trust blocking flag -> 2 failed; drop `merge_precheck` -> 2 failed; skip
  digest staleness -> 1 failed; invert skip_guard marker filter -> 2 failed.
- `verify_changed.py --base d6d7e341c`: **green · 514 passed, 0 failed, 1 skipped · static
  16.9 s + tests 535.9 s = 557.9 s · 40 of 885 files · run 20261219T122957-176135a99b**
  (code tip `9b55ba411`).
- `verify-static-changed BASE=d6d7e341c`: green 13 files; `static_delta --base d6d7e341c`:
  PASS 0 introduced; `check_sizes --changed` 13 files 0 over (land_obligations 671/700,
  land_check 699/700, land_rows 440/700, skip_guard 288/700, new test 248/700); `check_comments
  --changed`: 0 unmarked; seam: 0; `context_map --check`: green; `rederive.py`: clean;
  `tip_audit --require-tip`: 96/97, walls 4/4 current green reads, sole red the lander suite
  receipt stale at f3dab3b70; `worklog_lint`: 0 red.

## Next command (for the lander)
- At landing: `make land-check BASE=<pre-merge sha> ARGS=--precheck` on the clean merged tree,
  commit `evidence/precheck_obligations.json`, then `make land-suite` on the clean tree and
  commit `evidence/suite_green.json` (it carries the three precheck PASSED rows and is refused
  if the artifact is stale/missing or a required row is not PASSED).
- Merge with `lane/corpus-quality-gate-1` first if both land together; resolve
  `skip_guard.py` by keeping corpus lane's `CORPUS_RE`/`is_corpus_guard`/`corpus_skipped`
  with this lane's optional `markers` filter, keep `land_rows.skipped_rows` +
  `land_obligations.corpus_skips`, delete the corpus lane's fail-soft `land_rows.corpus_skipped`,
  then run `scripts/context_map.py --write` and `scripts/rederive.py`.
- `make land-suite` must re-earn the stale suite receipt (old floor receipt refused by design).
