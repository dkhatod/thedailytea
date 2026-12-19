# STATE — lane/landing-obligation-ledger-1-pass5 (docs-only followup; pass4 record below)

## Done
- **Pass5 (docs-only, no code/test logic):** closed the pass4 review followup 1 — corrected the
  two stale line counts below to measured `wc -l` at `9d4ddffbf` (`scripts/land_rows.py 532/700`,
  `scripts/tests/test_landing_receipt_evidence.py 380/700`) and dropped `scripts/view.py` from
  pass4 worklog row 24 and Files touched (`git log 18a09798b..9d4ddffbf -- scripts/view.py` empty;
  net diff 16 files). Worklog: `evidence/worklogs/lanes/landing-obligation-ledger-1-pass5.md`.
- **Pass4 record (counts corrected):** Closed the 4 pass3 review followups on `lane/landing-obligation-ledger-1-pass3` @ `18a09798b`
  with red-first tests (worklog: `evidence/worklogs/lanes/landing-obligation-ledger-1-pass4.md`):
  1. Precheck test selection named: pass3 worklog row 15 replaced with the replayable command
     `pytest scripts/tests/test_land_precheck.py -q -k 'not (an_e501 or expired_doc_page or
     stale_expected_pin or failing_owning_test_reds or clean_tree_is_green or selects_this_file)'`
     → **26 passed, 6 deselected** in 1.00 s; the six excluded nodeids are named there.
  2. `read_precheck` trust anchor: `suite_report` records the artifact's own sha256 as
     `obligations.precheck_sha256`; `read_precheck(root, expected_sha256)` verifies artifact
     bytes against it after writer/digest provenance checks, and `receipt_refusal` refuses a
     tampered/missing/wrong-anchor artifact. Duplicate JSON keys are refused in both the artifact
     (`read_precheck`) and the receipt (`land_check.suite_green` via
     `land_obligations.load_receipt` → `land_rows.unique_json`). Threat model documented in
     `docs/harness/LANDING.md`: receipt is the trust anchor; artifact + receipt are tracked; writer
     string and tree digest are provenance tags, not a security boundary.
  3. `receipt_refusal` still never trusts flags to accept, and now refuses an internally
     inconsistent block: `local_green`/`summary`/`deferred` contradicting statuses, non-boolean
     blocking flag, unknown state, unknown/extra/missing/duplicate ids.
  4. `comment-pins-whole-tree` and `walls-refresh-at-tip` (`required_when = "always"`) are named
     as enforced **outside the receipt** in `docs/harness/LANDING.md` next to the deferred list:
     whole-tree `scripts/check_comments.py` and `tip_audit`'s `certs` walls check
     (`make walls-refresh`); realistic receipts keep them deferred UNKNOWN and pass while any
     required `lander:land-suite` or `land-precheck:` row UNKNOWN is refused.
- Budgets: `land_rows.py 532/700`, `land_obligations.py 680/700`, `land_check.py 699/700`
  (line-neutral receipt loader), `skip_guard.py 288/700`, new test additions in
  `test_landing_receipt_evidence.py 380/700`. No comments added; no product/other lane changes.

## Proof
- **Pass5 docs-only checks (tip in report):** `wc -l` at `9d4ddffbf` = `land_rows.py 532`,
  `test_landing_receipt_evidence.py 380`; pass4 `git diff --name-only 18a09798b..9d4ddffbf`
  = 16 files (no `scripts/view.py`). `verify-static-changed BASE=9d4ddffbf` docs-only arm
  (0 python files differ, linters NOT run; 17 + 6 passed; comments 0; context-map green);
  `static_delta --base 9d4ddffbf` PASS (0 new / 0 pre-existing); `check_sizes --changed` vacuous
  green (no code change); `check_comments --changed` 0 unmarked; `rederive.py` clean (scenarios
  re-read green 49 cases); `log-lint` 0 red (238 enforced tracked logs); `tip_audit --require-tip`
  96/97 (sole red stale lander suite receipt), 0 of 4 walls STALE.
- Red-first: 6 new tests failed on pass3 source (`6 failed, 6 deselected`).
- Owning tests: **68 passed** in 14.49 s (test_landing_obligations, test_landing_receipt_evidence,
  test_land_check, test_land_suite_scope, test_skip_guard); named precheck unit selection
  **26 passed, 6 deselected** in 1.00 s; `test_land_check_red` + `test_land_suite_selection`
  10 passed in 8.06 s.
- Mutations: bypass receipt anchor check → 1 failed; bypass summary contradiction check → 1
  failed; remove duplicate-JSON strict parser → 2 failed; bypass unknown-id check → 1 failed.
- Checks: verify-static-changed green for 7 files; static_delta PASS (0 new, 0 pre-existing);
  sizes 7 changed files 0 over budget/ceiling (land_obligations 680/700, land_check 699/700,
  land_rows 532/700, skip_guard 288/700); seam 0; comments 0 unmarked; context_map green;
  rederive clean (walls 4/4 current green reads: sabotage 74/74, scenarios 49 cases,
  parameter-proofs 17/17, parity green); tip_audit 96/97 sole stale lander suite receipt,
  walls 0 of 4 stale; log-lint 0 red; verify_changed **green · 413 passed, 0 failed, 1 skipped ·
  static 12.0 s + tests 343.8 s = 358.3 s · 32 of 885 files · run 20261219T134418-04c2e57add**.

## Next command (for the lander)
- Run `make land-check BASE=<pre-merge sha> ARGS=--precheck` on the clean merged tree, commit
  `evidence/precheck_obligations.json`, then `make land-suite` on the clean tree and commit
  `evidence/suite_green.json` (its `obligations.precheck_sha256` must match the committed
  artifact).
