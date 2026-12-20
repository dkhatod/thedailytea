# ci-suite-green-stdout-fix-1 — work log

**Wall clock:** 2026-12-20T13:55:39-05:00 → 2026-12-20T14:25:00-05:00 (29 min)   **Commands:** 19   **Guarded seconds:** 145.36 s focused suite pass1; 27.91 s base named; 0.97 s new green; 3.49 s scope+regression pass2; 103.74 s focused pass2; 17.49 s named pair pass2
**Tip at start:** e8cd72e0e   **Tip at end:** final commit follows   **Base:** e8cd72e0e
**Worktree:** /private/tmp/wt-suitegreen   **Branch:** lane/ci-suite-green-stdout-fix-1
**Files touched:** scripts/land_check.py, scripts/tests/test_suite_green_stdout.py, scripts/tests/test_land_suite_scope.py, evidence/worklogs/lanes/ci-suite-green-stdout-fix-1.md

## LOG

```jsonl
{"t": "2026-12-20T13:55:39-05:00", "stamp": "observed", "why": "lane start"}
{"t": null, "stamp": "none", "cmd": "uv run pytest -q -p no:randomly scripts/tests/test_tip_audit.py::test_a_hand_signed_wall_is_unsigned_and_says_so_on_the_line_a_reader_decides_on scripts/tests/test_view.py::test_json_is_valid_jsonl_one_object_per_row[walls]", "exit": 0, "why": "base named reds passed (2 passed, 27.91 s) because the untracked worklog made the tree dirty; suite_green refused before the stdout print, masking the cycle"}
{"t": null, "stamp": "none", "cmd": "uv run pytest -q -p no:randomly scripts/tests/test_suite_green_stdout.py", "exit": 1, "why": "red-first fixture with current receipt + corpus_skipped=251: 2 failed in 0.92 s; tip-audit first line was land-suite corpus line and view walls --json JSONDecodeError"}
{"t": null, "stamp": "none", "cmd": "remove the corpus print from land_check.suite_green; uv run pytest -q -p no:randomly scripts/tests/test_suite_green_stdout.py", "exit": 0, "why": "green: 2 passed in 0.97 s"}
{"t": null, "stamp": "none", "cmd": "uv run pytest -q -p no:randomly scripts/tests/test_tip_audit.py scripts/tests/test_view.py scripts/tests/test_suite_green_stdout.py scripts/tests/test_land_check.py scripts/tests/test_land_check_red.py scripts/tests/test_land_check_review.py scripts/tests/test_land_check_sizes.py scripts/tests/test_land_check_workers.py", "exit": 0, "why": "focused tip-audit/view/land-check: 131 passed, 1 skipped in 145.36 s (clean-page baseline skipped on dirty worktree)"}
{"t": null, "stamp": "none", "cmd": "make verify-static-changed BASE=e8cd72e0e", "exit": 1, "why": "new test imports needed pyrefly ignore pragmas; ruff/pyrefly failed with 4 missing-import errors"}
{"t": null, "stamp": "none", "cmd": "make verify-static-changed BASE=e8cd72e0e (after pragmas)", "exit": 0, "why": "static-changed green for 2 changed python files: comments 0, sizes 0 over, context-map green; scoped green"}
{"t": "2026-12-20T14:08:00-05:00", "stamp": "observed", "why": "pass2 review blocker: update existing owner test to suite_green silent contract"}
{"t": null, "stamp": "none", "cmd": ".venv/bin/python -m pytest -q -p no:randomly scripts/tests/test_land_suite_scope.py::test_suite_check_names_corpus_skips_and_accepts_a_fresh_clone_receipt_with_corpus_present scripts/tests/test_suite_green_stdout.py", "exit": 1, "why": "red-first at reviewed tip: old owner test asserted removed suite_green corpus-skip stdout line; 1 failed, 2 passed in 0.84 s"}
{"t": null, "stamp": "none", "cmd": "rename test_suite_check_is_silent_and_accepts_a_fresh_clone_receipt_with_corpus_present, assert capsys silent for corpus-absent and corpus-present trees; .venv/bin/python -m pytest -q -p no:randomly scripts/tests/test_land_suite_scope.py scripts/tests/test_suite_green_stdout.py", "exit": 0, "why": "green: 15 passed in 3.49 s (refusal/truthfulness and run_suite printed-skip test preserved)"}
{"t": null, "stamp": "none", "cmd": "make verify-static-changed BASE=e8cd72e0e", "exit": 0, "why": "green 4 files against e8cd72e0e: comments 0 unmarked, sizes 0 over budget/ceiling, context-map green"}
{"t": null, "stamp": "none", "cmd": ".venv/bin/python -m pytest -q -p no:randomly scripts/tests/test_tip_audit.py::test_a_hand_signed_wall_is_unsigned_and_says_so_on_the_line_a_reader_decides_on 'scripts/tests/test_view.py::test_json_is_valid_jsonl_one_object_per_row[walls]'", "exit": 0, "why": "named pair pass2: 2 passed in 17.49 s"}
{"t": null, "stamp": "none", "cmd": ".venv/bin/python -m pytest -q -p no:randomly scripts/tests/test_land_suite_scope.py scripts/tests/test_suite_green_stdout.py scripts/tests/test_tip_audit.py scripts/tests/test_view.py scripts/tests/test_land_check.py scripts/tests/test_land_check_red.py scripts/tests/test_land_check_review.py scripts/tests/test_land_check_sizes.py scripts/tests/test_land_check_workers.py", "exit": 1, "why": "focused pass2: 142 passed, 2 failed, 1 skipped in 103.74 s; 2 failures are pre-existing stale wall certificates (sabotage/parameter-proofs/scenarios) whose inputs moved at pass1 derived commit 2f9629188, not this test fix"}
```

## Pass 2 — review blocker fix

Review blocker: existing owner test `scripts/tests/test_land_suite_scope.py::test_suite_check_names_corpus_skips_and_accepts_a_fresh_clone_receipt_with_corpus_present` still asserted `land_check.suite_green` prints the corpus-skip line; at reviewed tip 2f9629188 it failed (1 failed, 12 passed in 3.81 s). Fix: renamed it to `test_suite_check_is_silent_and_accepts_a_fresh_clone_receipt_with_corpus_present`, asserted `capsys` is silent on both the corpus-absent and corpus-present acceptance paths, kept both `OK` findings and obligations/precheck fixtures, kept refusal/truthfulness tests and `run_suite`'s printed-skip test unchanged, and corrected name/docstring to say `run_suite` owns the printed line. Implementation and new regression test unchanged.

Fresh pass2 commands and exits:
- Red-first at reviewed tip (old assertion): exit 1, 1 failed, 2 passed in 0.84 s.
- `test_land_suite_scope.py` + `test_suite_green_stdout.py`: exit 0, 15 passed in 3.49 s.
- Named real-tree pair (tip-audit hand-signed wall + view walls JSONL): exit 0, 2 passed in 17.49 s.
- Focused 9-file set (scope + new regression + tip-audit/view/land-check files): exit 1, 142 passed, 2 failed, 1 skipped in 103.74 s; failures are `test_tip_audit.py::test_the_flag_and_the_default_are_one_gate` and `::test_the_real_tree_carries_no_stale_certificate`, both stale wall certificates from pass1 derived commit 2f9629188 (sabotage census, parameter-proofs docs/size_budgets, scenarios worklog), not from this test-only fix.
- `make verify-static-changed BASE=e8cd72e0e`: exit 0, green 4 files, comments 0 unmarked, sizes 0 over budget/ceiling, context-map green.

## Reframe + Ambition

Reframe: the failure is a self-referential receipt cycle, not corpus presence or test timing. A committed green receipt unlocks a stdout side effect inside the pure audit check `suite_green`, which contaminates every caller (tip-audit page, view walls JSONL, census writer) only when the receipt is current. Local fresh-clone masked it because the older receipt redded before the print. Altitude: a receipt is data that certifies a tree; auditing it never writes to a caller's stdout. Depth: make the pure check silent and prove it on a fixture that is current and clean, where the old receipt cannot mask the defect. Range: skipped (one narrow audit fix). Speed skipped. Outside judge: red-first fixture tests, focused tip-audit/view/land-check suites, verify-static-changed. Rewritten brief: "Remove the unsolicited corpus-skip stdout print from land_check.suite_green while keeping run_suite's own reporting and refusal behavior; add a current-receipt fixture regression proving tip-audit's first line and view walls --json stay clean, then verify focused suites and static-changed."

## 1. Where I started, and why there

Started from the triage report's exact red nodeids and executed the named tests at base. They passed, not failed, because the newly opened worklog was untracked: `dirty(root)` refused the receipt before the green branch could print. That masking is the same self-reference class the brief describes, so the regression test had to own a clean committed fixture with a current receipt and `corpus_skipped > 0`.

## 2. The recon that paid, and the recon that did not

Paid: `grep` for `suite_green` and `corpus_skip_line` showed only `tip_audit.run_checks` calls `suite_green`, while `run_suite` already prints `corpus_skip_line` at its final receipt line; no other pure/query caller needed changes. Paid: existing `test_land_check` fixture pattern confirmed the minimal valid obligations/precheck block. Did not pay: running the real-tree named tests at base (27.91 s) because the dirty worktree masked the cycle; kept only as evidence.

## 3. Decisions, and what decided them

- Delete the two-line `if corpus: print(...)` in `scripts/land_check.py::suite_green`: the check only records an audit finding; its caller owns output.
- Leave `run_suite`'s `if corpus_count: print(corpus_skip_line(...))` intact: that is the suite-run report and its exit code is unchanged.
- Add `scripts/tests/test_suite_green_stdout.py` with a temp git fixture whose receipt matches the tree and names 251 corpus skips; assert `tip_audit.main([])` first line is the verdict and `view.main(["walls", "--json"])` parses as JSONL. A new test file avoids pushing `test_tip_audit.py` past its 700-line ceiling and keeps the fixture focused.
- Do not add a new audit/page field: the receipt's obligations status already records the corpus skip reason; no page baseline changed.

## 4. Dead ends, with their price

- Expected the real-tree named tests to red at base; they passed in 27.91 s because the untracked worklog made the tree dirty and `suite_green` redded on the dirty guard before the print. Signal: both tests green while the triage showed CI red. Fix: fixture test independent of worktree cleanliness.
- First fixture draft wrote precheck evidence before committing base files, leaving an empty digest and a stale-precheck refusal (1 failed run, ~0.9 s). Signal: `required obligation 'merge-audit' ... precheck evidence not PASSED`. Fix: commit base first, then precheck evidence, then receipt.

## 5. What I could not find

No caller outside `tip_audit.run_checks` consumes `suite_green`; I found no need for a page/rederive field because the receipt already carries `corpus_skipped` and the obligations status explains the absent corpus. I did not run full land-suite or regenerate the receipt; the lander does that at the final tip.

## 6. Where I waited

Focused suite ran 145.36 s in background; waited for completion. The real-tree base named pair took 27.91 s. No other waits ≥ 30 s.

## 7. What I would delete, and what I would keep

Delete: the stdout print from the pure audit check (done). Keep: the fixture test's committed current receipt, because it isolates the defect from the self-referential worktree state that hid it locally.

## 8. What I would tell the next lane, in three lines

Do not trust the real-tree tip-audit/view reds in a dirty worktree: a stale or dirty receipt refuses before the stdout print and hides the cycle. Build a committed temp repo where the receipt matches the tree and `corpus_skipped > 0`; assert the first line and JSONL directly. Pure checks record findings; only the owning command prints.

## 9. Honest numbers

- Base named tests: 2 passed, 27.91 s (evidenced).
- Red-first regression: 2 failed, 0.92 s (evidenced).
- Green regression: 2 passed, 0.97 s (evidenced).
- Focused tip-audit/view/land-check: 131 passed, 1 skipped, 145.36 s (evidenced).
- verify-static-changed: exit 1 then exit 0, comments 0, sizes 0 over (evidenced).

## Performance

No perf change: removed two output lines from an audit check; no queries, suite execution, digest work, or runtime path changed.

## Cleanup

Own scratch only: new worktree /private/tmp/wt-suitegreen created via `git coworktree add`; no old worktrees/storage/corpus deleted. Worktree-local ignored `.venv` created by `uv run` for tests; no tracked scratch remains beyond the intended code, test and worklog. Focused tests left no committed artifacts.

## Friction

Obstacle: the named real-tree reds pass in a worktree that has an untracked worklog, because `suite_green` refuses a dirty tree before reaching the stdout print. Cost: one 27.91 s base run that looked green and did not reproduce the CI failure. Smallest fix: the committed current-receipt fixture test added in this lane already reproduces the cycle independently of worktree cleanliness.

## Limits / could_not_check

- Did not run full land-suite or regenerate `evidence/suite_green.json`; the lander regenerates the receipt at the final tip (receipt is stale after this tracked change).
- Did not run full `verify-fast` or full suites; focused suites and scoped `verify-static-changed` ran.
- `make log-lint` remains red only on pre-existing tracked log `land-79-lander-r4.md` (unchanged at base e8cd72e0e; opening row is not `lane start`); this lane's worklog blocks are valid.
- The clean-page size baseline in `test_view.py` skipped because the worktree is dirty; after the fix the page output is unchanged (no print) and the dirty/stale path remains covered by existing tests.
- Pass2 focused set still reports 2 stale-wall failures (sabotage, parameter-proofs, scenarios) because pass1's derived commit moved their inputs; walls refresh and receipt regeneration remain lander work at the final tip, not part of this test-only blocker fix.

## 10. Tools I did not use, and why

- `make verify-fast` — not_needed: narrow one-file audit fix; focused tip-audit/view/land-check suites plus verify-static-changed ran.
- `make verify-full` — not_run: full suite/soak is CI/nightly scope; lander runs land-suite at final tip.
- `make verdict` — not_run: no merge/push in this lane.
- `make cost` — not_used: bounded local test measurements, no spend path.
- `make explain` — not_used: target behavior read directly in Makefile and scripts.
