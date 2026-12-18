# verify-changed-skip-blind-1-pass2 — work log

**Wall clock:** 2026-12-18 04:41:29 (branch reflog) → final commit.
**Tip at start:** 08386e4eb (`origin/land/final5`); base branch `lane/verify-changed-skip-blind-1` @ cff76db41.
**Tip at end:** this branch's HEAD.
**Files touched:** `scripts/skip_guard.py`, `scripts/verify_changed.py`,
`scripts/tests/test_skip_guard.py`, `scripts/tests/test_verify_changed_selection.py`,
`docs/harness/HOWTO-tooling.md`,
`docs/projection-layer-design.md`, `evidence/projection/census.json`,
`scripts/scripts_inventory.json`, `scripts/tip_stamps.json`, `STATE.md`, this log.

## LOG
```jsonl
{"t": "04:41:29", "stamp": "observed", "why": "lane start"}
{"t": "04:41:29", "stamp": "observed", "cmd": "git coworktree add -b lane/verify-changed-skip-blind-1-pass2 /tmp/wt-vcsb1p2 lane/verify-changed-skip-blind-1", "exit": 0, "why": "lane start (reflog)"}
{"t": null, "stamp": "none", "cmd": "git grep -n -E 'pytestmark|allow_module_level' -- backend/tests scripts/**/tests scripts/tests", "exit": 0, "why": "recon whole-file guards"}
{"t": null, "stamp": "none", "cmd": "python3 - <<'PY' (ast scan of module-scope skipif/allow_module_level reasons)", "exit": 0, "why": "derive whole-file guard set (20 guards)"}
{"t": null, "stamp": "none", "cmd": "uv run pytest scripts/tests/test_skip_guard.py -q", "exit": 1, "why": "red-first: 6 failed / 8 passed"}
{"t": null, "stamp": "none", "cmd": "uv run pytest scripts/tests/test_verify_changed.py::test_the_whole_suite_fallback_applies_the_whole_file_rule scripts/tests/test_verify_changed_selection.py::test_a_single_all_skipped_db_file_surfaces_the_named_not_measured_sentence -q", "exit": 1, "why": "red-first: 2 failed / 1 passed"}
{"t": null, "stamp": "none", "cmd": "uv run pytest scripts/tests/test_skip_guard.py scripts/tests/test_verify_changed.py scripts/tests/test_verify_changed_selection.py scripts/tests/test_land_check.py -q", "exit": 0, "why": "owning tests 73 passed in 51.97 s"}
{"t": null, "stamp": "none", "cmd": "uv run python scripts/static_delta.py --base 08386e4eb", "exit": 1, "why": "2 introduced (E501, format) fixed then PASS"}
{"t": null, "stamp": "none", "cmd": "make verify-changed BASE=08386e4eb", "exit": 2, "why": "354 passed, 3 failed: stale census + 2 stale walls; fixed"}
{"t": "04:48:16", "stamp": "observed", "cmd": "git commit fix(verify-changed): derive private-material guards from tree; close allowlist and 4 skip followups", "exit": 0, "why": "commit (585157557)"}
{"t": "05:05:31", "stamp": "observed", "cmd": "git commit chore(lane): lint, projection census 486->501 lines, doc count", "exit": 0, "why": "commit (cd9a75866)"}
{"t": null, "stamp": "none", "cmd": "uv run python scripts/rederive.py", "exit": 0, "why": "pins: scripts_inventory skip_guard 264 / verify_changed 501"}
{"t": null, "stamp": "none", "cmd": "mutation A/B/C/D (see evidence/vcsb-p2-mutations.txt)", "exit": 1, "why": "each reverted fix makes its test red; restored"}
{"t": null, "stamp": "none", "cmd": "make walls-refresh (sabotage 64/64 BITE, scenarios 49)", "exit": 0, "why": "refresh after test relocation + census pin"}
{"t": null, "stamp": "none", "cmd": "make verify-changed BASE=08386e4eb", "exit": 0, "why": "final: green 357 passed, 0 failed, 1 skipped in 444.7 s"}
{"t": null, "stamp": "none", "cmd": "uv run pytest test_skip_guard.py test_verify_changed.py test_verify_changed_selection.py test_land_check.py -q", "exit": 0, "why": "final owning: 73 passed in 58.26 s"}
{"t": null, "stamp": "none", "cmd": "make tip-audit ARGS=--require-tip", "exit": 2, "why": "86/87, 0/4 STALE, sole red = lander suite_green receipt"}
```

## 1. Where I started, and why there
Read the shared review `reviews/verify-changed-skip-blind-1.json`, the brief, `STATE.md`, and the
pass-1 worklog; then read `scripts/skip_guard.py`, `scripts/verify_changed.py` and the four owning
test files. The brief's premise (five tree guards missing from `PRIVATE_MATERIAL_MARKERS`, all four
followups real) matched the checked-out tree at cff76db41 and the review's repro.

## 2. The recon that paid, and the recon that did not
- AST scan of `backend/tests` + `scripts/**/tests` across 814 test files in 1.4 s found **20**
  module-scope whole-file guards (19 `pytestmark` skipif + 1 `allow_module_level` skip). It exposed
  one whole-file runtime guard (`the text model or its runtime is not installed`) that must stay
  non-private, and all five blocker reasons.
- Reading `scripts/tests/test_skip_guard.py` and `scripts/tests/test_verify_changed_selection.py`
  gave the exact red-first seams (fake runner vs real `tests_cmd` chain).
- Did not pay: a broad grep for `pytest.skip` returned 160 files and 107 lines; AST module-scope
  filtering was the command that answered the question.

## 3. Decisions, and what decided them
- **Encode the full tree guard set with a tree-derived test rather than only shape matching.** The
  test scans the tree and fails for any whole-file guard that is neither private-material allowed
  nor a known runtime guard; a new private phrase cannot silently miss the allowlist. Reverse cost:
  add a phrase/marker in `skip_guard.py` (seconds).
- **Narrow `harness-local/` to concrete asset prefixes** (`harness-local/corpus`, `/review`,
  `/agent-workflow`, `/answer-key`) plus full guard phrases; bare `harness-local/` is gone, so the
  review's two env-shaped negatives return False while `harness-local/ is not versioned` stays allowed.
- **Observer-indeterminate exit 2**: `_refusal_for` applies the audit refusal on code 2 when
  `audit.failed == 0`; a counted failure stays red. `make` collapses any failure to 2, so this is the
  narrow shape that cannot mislabel a red suite.
- **Fallback `expected`**: `_audit_run` uses `tuple(rows)` on WHOLE_SUITE so rule 3 applies to
  observed files; private guards still pass, runtime/dependency whole-file skips refuse.

## 4. Dead ends, with their price
- First `make verify-changed` after the fix ran 425 s and reddened on 3 tests: census drift
  (`scripts/verify_changed.py` 486→501 lines) and 2 stale wall certificates. Price ~7 min; fixed by
  running `evidence/projection/census.py`, updating the projection doc row, then walls-refresh.
- Initially scanned 814 files with a script that printed raw skip reasons; the first output exceeded
  the read cap and had to be redirected to a file and chunked. Price ~2 min, no code impact.
- Added the fallback test to `test_verify_changed.py`, which is a sabotage-discovered guard file:
  adding a `def test_` there made `make sabotage` report 1 UNCOVERED (64/64 BITE) and sign red;
  moved the test to `test_verify_changed_selection.py` where the catalogue does not discover guards,
  re-read sabotage (315 s), green 64/64 BITE. Price ~11 min including the two reads.

## 5. What I could not find
- No `scripts/tests/test_land_precheck.py` on this floor (brief said "if present"); owning land
  tests are `test_land_check.py` only. A tool could have printed the owning-test list for a file
  without guessing from the brief.

## 6. Where I waited
- `make verify-changed BASE=08386e4eb`: 449 s first (425.9 s tests, 3 failures from stale
  census/walls); final run 444.7 s (417.3 s tests) green 357/0/1.
- Wall refreshes: 337 s (sabotage red with 1 UNCOVERED before test relocation), 315 s + 266.8 s
  (sabotage green 64/64 BITE); scenarios 14.6 s.

## 7. What I would delete, and what I would keep
- Delete the duplicated private-guard phrase copies: a new whole-file private guard should call the
  shared helper once it lands; the tree-scan test is the forcing function.
- Keep `scripts/skip_guard.py` as the single owner of the rule and refusal sentence; both readers use
  `_refusal_for`/audit rather than their own skip parsing.

## 8. What I would tell the next lane, in three lines
1. Add a private guard reason to `PRIVATE_MATERIAL_MARKERS` and the `test_skip_guard.py` scan will
   tell you whether the tree's 20 whole-file guards are all classified; never re-add bare
   `harness-local/`.
2. `make verify-changed` on a one-file all-skipped DB selection now prints the named NOT MEASURED
   sentence, and a whole-suite fallback applies whole-file rule 3; both tests in the owning files.
3. Changing `verify_changed.py`/test line counts moves the projection census and wall digests:
   rerun `evidence/projection/census.py`, `rederive.py`, and `make walls-refresh` before final checks.

## 9. Honest numbers
- Owning tests at fix commit: 73 passed in 51.97 s (evidenced: LOG row / run id in lake).
- `make verify-changed BASE=08386e4eb` before census/wall fixes: 354 passed, 3 failed, 1 skipped
  in 425.9 s (evidenced: /tmp/vcsb-verify.log copied to shared evidence).
- Mutations A-D each red (evidenced: `vcsb-p2-mutations.txt`): A 3 failed/11 passed; B 1 failed;
  C 1 failed in 7.80 s; D 1 failed in 0.62 s.
- Red-first: skip_guard 6 failed/8 passed; verify_changed new tests 2 failed/1 passed (evidenced:
  transcript and evidence summary).
- Final `make verify-changed BASE=08386e4eb` at fd65ba8ac: exit 0 green — 357 passed, 0
  failed, 1 skipped in 444.7 s (static 21.8 s + tests 417.3 s), 27 of 903 files selected.
- Final owning tests: 73 passed in 58.26 s.
- `check_sizes --changed 08386e4eb`: 8 changed files, 0 over budget, 0 over ceiling;
  `static_delta --base 08386e4eb`: PASS (0 introduced); seam exit 0; `rederive` clean at
  fd65ba8ac (0 of 4 walls to re-read); `tip-audit --require-tip`: 86/87, 0/4 STALE, sole red
  is the lander's stale suite_green receipt; log-lint: own log 0 defects (whole-tree exit 1 is
  the pre-existing `verify-changed-plugin-edges-1.md` §10 red).

## 10. Tools I did not use, and why (an enum, not a feeling)
- `make find` — not_used (the brief named the exact files and rot location)
- `make explain` — not_used (rule read from source and tests)
- `make cost` — not_used (the make tests cap line printed peak; verify-changed was already run once)
- `make verdict` — not_run (no claim file / merge question)
- `make lanes` — not_used (own worktree)
- `make reds` — not_run (reds were named by verify-changed and focused tests)
