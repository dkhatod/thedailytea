# landing-obligation-ledger-1-pass4 — work log

Close the four pass3 review followups on `18a09798b`: name the precheck selection, anchor
`read_precheck` to the receipt's artifact sha256, refuse self-contradicting receipt blocks, and
name the two outside-receipt required gates.

## LOG

```jsonl
{"t":null,"stamp":"none","why":"lane start"}
{"t":null,"stamp":"none","cmd":"git coworktree add -b lane/landing-obligation-ledger-1-pass4 /tmp/wt-lol1p4 lane/landing-obligation-ledger-1-pass3","exit":0,"why":"base 18a09798b"}
{"t":null,"stamp":"none","cmd":"pytest scripts/tests/test_landing_receipt_evidence.py -q -k 'anchor or duplicate_json_keys or self_contradicting or unknown_duplicate or named_outside or suite_green_refuses'","exit":1,"why":"red-first: 6 failed on pass3 source (anchor, duplicate artifact/receipt JSON keys, self-contradicting flags/summary, unknown/duplicate ids, outside-gates doc)"}
{"t":null,"stamp":"none","cmd":"pytest scripts/tests/test_landing_obligations.py scripts/tests/test_landing_receipt_evidence.py scripts/tests/test_land_check.py scripts/tests/test_land_suite_scope.py scripts/tests/test_skip_guard.py -q","exit":0,"why":"68 passed in 14.49 s"}
{"t":null,"stamp":"none","cmd":"pytest scripts/tests/test_land_precheck.py -q -k 'not (an_e501 or expired_doc_page or stale_expected_pin or failing_owning_test_reds or clean_tree_is_green or selects_this_file)'","exit":0,"why":"26 passed, 6 deselected in 1.00 s"}
{"t":null,"stamp":"none","cmd":"pytest scripts/tests/test_land_check_red.py scripts/tests/test_land_suite_selection.py -q","exit":0,"why":"10 passed in 8.06 s"}
{"t":null,"stamp":"none","cmd":"mutation A: ignore receipt precheck_sha256 anchor in receipt_refusal -> pytest -k anchor","exit":1,"why":"1 failed: tampered artifact accepted"}
{"t":null,"stamp":"none","cmd":"mutation B: bypass summary contradiction check -> pytest -k self_contradicting","exit":1,"why":"1 failed: summary.failed=1 accepted on PASSED statuses"}
{"t":null,"stamp":"none","cmd":"mutation C: drop duplicate-key JSON parser -> pytest -k duplicate_json_keys","exit":1,"why":"2 failed: duplicate artifact and receipt keys accepted"}
{"t":null,"stamp":"none","cmd":"mutation D: bypass unknown-id check -> pytest -k unknown_duplicate","exit":1,"why":"1 failed: ghost-obligation accepted"}
{"t":null,"stamp":"none","cmd":"git commit -m 'fix(landing): anchor precheck receipt, refuse contradictions, name outside gates'","exit":0,"why":"f4165f536 code, tests, docs, worklog, STATE"}
{"t":null,"stamp":"none","cmd":"uv run ruff format <7 changed python files>","exit":0,"why":"2 files reformatted; first verify-static-changed had E501 wrap in test_land_suite_scope then format diff in test_landing_receipt_evidence"}
{"t":null,"stamp":"none","cmd":"make verify-static-changed BASE=18a09798b","exit":0,"why":"green for 7 file(s) against 18a09798b"}
{"t":null,"stamp":"none","cmd":"make log-lint","exit":0,"why":"237 enforced tracked logs, 0 red"}
{"t":null,"stamp":"none","cmd":"uv run python scripts/rederive.py","exit":0,"why":"updated scripts_inventory.json, evidence/projection/census.json, docs/projection-layer-design.md, scripts/view.py; walls-refresh re-read 3/4 at fee3e1c9e (sabotage ok red 71/74, 3 BASELINE RED; parameter-proofs 17/17 green; scenarios 49 cases green), commits fee3e1c9e + 483e10c53"}
{"t":null,"stamp":"none","cmd":"uv run python scripts/static_delta.py --base 18a09798b","exit":0,"why":"PASS — 0 new, 0 pre-existing"}
{"t":null,"stamp":"none","cmd":"uv run python scripts/check_sizes.py --changed 18a09798b --base 18a09798b","exit":0,"why":"7 changed files, 0 over budget/ceiling; land_obligations 680/700, land_check 699/700, test_land_check 658/700, test_landing_obligations 648/700"}
{"t":null,"stamp":"none","cmd":"uv run python scripts/check_comments.py --changed 18a09798b","exit":0,"why":"0 unmarked comments added"}
{"t":null,"stamp":"none","cmd":"uv run python harness/bin/harness.py check --fail-on-seam --base 18a09798b","exit":0,"why":"no seam touches detected"}
{"t":null,"stamp":"none","cmd":"uv run python scripts/context_map.py --write && --check","exit":0,"why":"green — context-map.json matches this tree (685 docs, 532 orphans)"}
{"t":null,"stamp":"none","cmd":"uv run python scripts/tip_audit.py --require-tip","exit":1,"why":"96/97 checks pass, 1 red (sole stale lander suite receipt read at f3dab3b70); 0 of 4 walls STALE, walls 4/4 current (sabotage ok red read, parameter-proofs/scenarios/parity ok green)"}
{"t":null,"stamp":"none","cmd":"uv run python scripts/verify_changed.py --base 18a09798b --plan","exit":0,"why":"32 attributable test files; full scoped gate row appended after its run"}
{"t":null,"stamp":"none","cmd":"uv run python scripts/rederive.py (final clean tip)","exit":0,"why":"walls-refresh re-read sabotage green 74/74 guards bit (177.1 s) and scenarios green 49 cases (6.7 s) at 86530f51e; parameter-proofs/parity kept; every pin matches"}
{"t":null,"stamp":"none","cmd":"uv run python scripts/verify_changed.py --base 18a09798b","exit":0,"why":"green · 413 passed, 0 failed, 1 skipped · static 12.0 s + tests 343.8 s = 358.3 s · selected 32 of 885 test file(s) · run 20261219T134418-04c2e57add"}
```

**Wall clock:** untimed (t rows null, stamp none)   **Commands:** 24   **Guarded seconds:** unknown
**Tip at start:** 18a09798bd05f286f979f021a6993d659b623c88   **Tip at end:** final sha in the report   **Files touched:** scripts/land_rows.py, scripts/land_obligations.py, scripts/land_check.py, scripts/tests/test_landing_obligations.py, scripts/tests/test_landing_receipt_evidence.py, scripts/tests/test_land_check.py, scripts/tests/test_land_suite_scope.py, docs/harness/LANDING.md, evidence/worklogs/lanes/landing-obligation-ledger-1-pass3.md, evidence/worklogs/lanes/landing-obligation-ledger-1-pass4.md, STATE.md, scripts/scripts_inventory.json, evidence/projection/census.json, docs/projection-layer-design.md, scripts/view.py, scripts/tip_stamps.json, evidence/context-map.json

## 1. Where I started, and why there
Read the pass4 brief, HEAD.md and the pass3 review; created the pass4 worktree from pass3 tip
`18a09798b`. The four followups were documentation precision (precheck selection), precheck
artifact authentication, receipt contradiction refusal, and naming the two deferred `always`
gates outside the receipt.

## 2. The recon that paid, and the recon that did not
- `grep` + `sed` on `land_rows.py`, `land_obligations.py`, `land_check.py` located the exact
  refusal and receipt-writing seams; `--collect-only` on `test_land_precheck.py` enumerated 32
  nodeids and proved the pass3 25/7 selection was unreplayable (6 scratch_tree exclusions = 26/6).
- Writing the six new tests first and running them on pass3 source paid: all 6 failed, showing the
  tampered artifact/wrong anchor accepted, duplicate JSON keys accepted, contradiction accepted,
  ghost/duplicate ids accepted, and the outside-gates sentence missing.
- Inspecting `test_landing_obligations.py`/`test_land_check.py`/`test_land_suite_scope.py`
  fixture blocks was necessary to add `precheck_sha256` without weakening realistic PASS fixtures.

## 3. Decisions, and what decided them
- Recorded the artifact's own sha256 in the suite receipt as `obligations.precheck_sha256` and
  verified it in `read_precheck(root, expected_sha256)`; the receipt is the trust anchor, both
  files are tracked, and writer/digest remain provenance tags (documented in LANDING.md). Reversal
  cost: one field plus one digest compare.
- Kept `receipt_refusal`'s derived requirement pass unchanged, then added internal consistency
  checks (summary/local_green/deferred vs statuses, boolean blocking, known/missing/extra/dup ids)
  so flags are never trusted to accept and a writer bug cannot silently land green.
- Reused one duplicate-key JSON parser (`land_rows.unique_json`) for artifact and receipt; changed
  `land_check.py` line-neutrally via `land_obligations.load_receipt` to keep 699/700.
- Named the two outside gates in LANDING.md next to the deferred list (whole-tree
  `scripts/check_comments.py`; `tip_audit.certs` walls check / `make walls-refresh`) rather than
  making the receipt impossible by requiring lander-step rows the suite never runs.
- Corrected pass3 worklog row 15 to the exact `-k` expression and 26/6 count; pass4 worklog/STATE
  name the same selection.

## 4. Dead ends, with their price
- First restore after temporary mutations copied a source file with the same second mtime/size, so
  a stale `.pyc` made the unknown-id test appear red; deleting `scripts/__pycache__/land_rows*.pyc`
  fixed it (cost: two minutes of confusion, one command).
- Reordering `read_precheck` to check writer before anchor was required to preserve the existing
  "not written by" refusal wording; checking anchor first broke that test (cost: one test rerun).

## 5. What I could not find
No unresolved question; the one-off selection's original seventh nodeid in pass3 is unrecoverable,
so the correction states the replayable 26/6 selection rather than inventing a 25/7 one.

## 6. Where I waited
rederive's walls-refresh ran twice: first re-read 3/4 walls at fee3e1c9e (sabotage red read 71/74 with 3 BASELINE RED 237.5 s, parameter-proofs 68.1 s, scenarios 6.6 s, total 259.0 s), then at final tip 86530f51e re-read sabotage green 74/74 (177.1 s) and scenarios green 49 cases (6.7 s, total 244.1 s); verify_changed 358.3 s; owning tests 14.49 s; precheck unit 1.00 s.

## 7. What I would delete, and what I would keep
Delete the vague "<7 scratch cases>" shorthand in worklogs (replaced by exact `-k`); keep the
derived-status requirement pass independent of flags plus the new consistency refusal.

## 8. What I would tell the next lane, in three lines
Run owning tests before mutations and clear stale `__pycache__` after restoring a temp mutation;
fixtures building a green receipt must set `precheck_sha256` to the artifact bytes; the receipt —
not the artifact — is the trust anchor.

## 9. Honest numbers
- Precheck unit selection 26/6 in 1.00 s (evidenced); owning tests 68 passed 14.49 s (evidenced);
  pass3's 25/7 was unreplayable (evidenced by collect-only 32 tests and the 26/6 run).
- Mutation counts 1/1/2/1 failed (evidenced by the runs above).
- Static/delta/sizes/comments/seam/tip-audit/log-lint results above (evidenced by the commands in LOG); verify_changed green 413 passed, 0 failed, 1 skipped in 358.3 s over 32 selected files (run 20261219T134418-04c2e57add, evidenced); final walls reads sabotage 74/74 green, scenarios 49 green, parameter-proofs 17/17 green, parity green (evidenced by rederive/tip_audit).
- Time saved/lost: not measured beyond the two-minute stale-`pyc` dead end (unevidenced).

## 10. Tools I did not use, and why (an enum, not a feeling)
- make find — not_used (targeted grep/sed on known files was faster)
- make explain — not_used (no gate red needed explanation; brief named the exact checks)
- make cost — not_used (all commands bounded and short)
- make verdict — not_run (no wide gate run in lane; static delta used instead)
- make lanes — not_used (single lane worktree; no overlapping edit seen)
- make evidence — not_used (writing worklog directly under the tracked path)
