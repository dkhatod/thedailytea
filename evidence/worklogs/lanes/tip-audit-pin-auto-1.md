# tip-audit-pin-auto-1 — work log

Lane: tip-audit-pin-auto-1, base origin/land/final5 @ 9c079cb3b (60 sabotage anchors, walls
page 83/83). Branch lane/tip-audit-pin-auto-1, worktree /tmp/wt-tapa1. No merge, no push;
never land-suite/verify-fast/verify-full.

## LOG

```jsonl
{"t": "2026-12-17T22:51:23-05:00", "stamp": "observed", "why": "lane start"}
{"t": "2026-12-17T22:51:30-05:00", "stamp": "observed", "cmd": "scripts/rederive.py", "exit": 0, "why": "walls green at 2b15270f7 (sabotage 60/60, parameter-proofs 17/17); stamps committed df6dc5cc1"}
```

## Problem
`evidence/projection/census.py` carried `RECORDED_BASELINES["tip-audit checks"]` as a hand
integer. Every lane adding a sabotage catalogue row or parameter-proofs row moved the walls
page denominator (70 -> 78 -> 82 -> 83 here) while the pin stayed put; the strengthened
`test_view` guard red on the lane's dirty tree, and each lane had to hand-edit census.py,
census.json, the projection doc quotes and re-read the sabotage wall. The byte baseline (413 B)
could not see the drift because the page size did not change.

## Fix — the pin is derived from the checks the page grades
- `scripts/tip_audit.py`: `run_checks(root)` is the one six-check list (`anchors`, `census`,
  `agree`, `shared`, `reachability`, `suite_green`); `main` and `view._audit` both call it
  before `certs`, and `checked_count(root) = len(run_checks(root).findings)` is the clean-tree
  denominator. A seventh check added to `run_checks` moves the page and the count together.
- `evidence/projection/census.py`: `RECORDED_BASELINES` no longer carries `tip-audit checks`;
  `measure_pages` adds `tip_audit_checks` via `tip_audit.checked_count(ROOT)`, and
  `byte_baselines` writes it as `"tip-audit checks"`.
  `projection_quotes.py` already re-quotes the doc's §2 row and §7 line from census.json, so
  `rederive.py` now updates pin + doc quotes in one run.
- `scripts/tests/test_view.py`: the strengthened guard (`total == checks + stale + hand`) and
  the clean-page byte comparison are unchanged; the failure line now says to run
  `uv run python scripts/rederive.py` instead of hand re-recording.
- What remains manual by design: `census.json` is an input of the sabotage wall, so on a clean
  tree `rederive.py`'s stamp step still has to re-read sabotage (the wall run itself, not the
  pin number).

## Tests, red-first and mutation
- `scripts/tests/test_rederive_docs.py::test_a_new_catalogue_row_moves_the_derived_tip_audit_pin`
  (moved here from `test_projection_census.py`, which sits at its 700-line budget):
  a scratch `head_tree` gets one fake sabotage catalogue row; before the fix (HEAD at the floor)
  the test failed `a new sabotage row must move the derived tip-audit checks pin: 83 -> 83`;
  after commit it passes and `projection_quotes.py --write` re-quotes `84 checks` in the doc.
- `scripts/tests/test_tip_audit.py::test_the_derived_check_count_sums_the_checks_and_moves_with_a_catalogue_row`:
  stubs the five non-anchor checks and asserts one row gives 6 findings, two rows give 7, and
  all five checks are invoked each time (so `checked_count` is the sum, not a constant).
- Mutation: commit `31cd0fa30` replaced `tip_audit.checked_count(ROOT)` with `return 83`; the
  fake-row test returned red `83 -> 83`; reset to the derived commit, green again.

## Recon and dead ends
- The floor moved from dc03238a2 to 9c079cb3b during recon; the lane reset onto 9c before the
  first commit (pin 83, 60 anchors, strengthened guard already present).
- An empty ignored directory at the tracked `frontend/node_modules` symlink target (another
  worktree's artifact) made `census.py` add `frontend/node_modules/` to the scenarios wall's
  input list; removing the empty directory restored the floor's census bytes. That symlink is
  pre-existing floor debt, not this lane's.
- Tests using `head_tree` exercise HEAD, so the red-first and mutation commits were made on
  the lane branch and the mutation commit reset; no mutation remains.

## Three lines for the next lane
- Add rows freely; run `uv run python scripts/rederive.py`, then commit and run it again clean
  so the wall stamps (sabotage is stale when census.json moves) are recorded.
- If the walls guard reds, read the pin in `evidence/projection/census.json`; it is derived,
  never hand-edited.
- Do not copy `RECORDED_BASELINES` for a count the page computes; use `run_checks`.

## Checks at df6dc5cc1
- Owning tests (`test_view`, `test_tip_audit`, `test_projection_census`,
  `test_projection_quotes`, `test_rederive_docs`): 112 passed, 1 skipped. The skip is the
  `test_view` clean-byte branch because the lane cannot run land-suite, so the suite receipt is
  stale; the strengthened guard ran and passed on page 82/83 · 1 red · 0 of 4 STALE (83 = pin 83
  + 0 stale + 0 hand).
- `scripts/rederive.py` clean at df6dc5cc1: exit 0, 0 of 4 walls to re-read, census/doc/view
  pins unchanged. Wall stamps: sabotage 60/60 and parameter-proofs 17/17 green at 2b15270f7;
  scenarios 49 and parity 76 kept at their own shas.
- `check_sizes.py --changed 9c079cb3b`: exit 0, 0 over budget (recorded budgets: census.py
  784 named debt at its recorded budget, tip_audit.py 634; tests kept under the 700 ceiling).
- `static_delta.py --base 9c079cb3b`: PASS, 0 introduced / 0 pre-existing / 0 fixed.
- `harness/bin/harness.py check --fail-on-seam --base 9c079cb3b`: exit 0, no seam touches.
- `check_doc_citations.py`: exit 0. `tip-audit --require-tip`: exit 1, page 82/83 · 1 red
  (suite receipt stale at this lane tree; the lander runs land-suite). `log-lint`: own worklog
  green (§10 + `## LOG`); 31 pre-existing red logs unchanged.

## 10. Tools I did not use, and why (an enum, not a feeling)
- `make find` — not_used: searched with grep directly.
- `make explain` — not_used: not needed to derive the walls count.
- `make cost` — not_used: no cost question in this lane.
- `make verdict` — not_run: lane ran the individual owning tests and gates; verdict is the merge gate.
- `make lanes` — not_used: no lane record query needed.
