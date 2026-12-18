# ci-owner-tests-red-pass2 — work log

**Wall clock:** 2026-12-17T12:03:58-05:00 → 2026-12-17T12:25:00-05:00 (~21 min)   **Commands:** 26   **Guarded seconds:** ~840
**Tip at start:** f17d64bb0 (after the stack merge, see §1)   **Tip at end:** a92ffc7eb (+ the worklog/STATE edit on top)   **Files touched:** 18

## LOG

```jsonl
{"t": "2026-12-17T12:03:58-05:00", "stamp": "observed", "why": "lane start"}
{"t": null, "stamp": "none", "cmd": "git fetch origin; git coworktree add -b lane/ci-owner-tests-red-pass2 /tmp/wt-ciot2 origin/land/final5", "exit": 0, "why": "worktree at 34d5c55b4; read the brief, docs/harness/HEAD.md, reviews/ci-owner-tests-red.json, the lane worklog and the three owners (tests_cmd.py, tests_reds.py, land_check._summary) plus arm_trace.py"}
{"t": null, "stamp": "none", "cmd": "git merge --no-ff --no-commit ddfd51cd6", "exit": 0, "why": "5 conflicts as the review predicted (STATE, projection doc, census, test_script_cli_imports comment, tip_stamps); resolved derived files to origin, STATE rewritten, EXPECTED 173 -> 174 naming both tests_reds.py and land_train.py"}
{"t": null, "stamp": "none", "cmd": "VISIBILITY_HOME=/tmp/ciot2-runs uv run pytest scripts/tests/test_tests_reds.py scripts/tests/test_land_check.py::test_the_owner_tests_summary_shows_the_counts_line_a_red_run_printed -q", "exit": 1, "why": "red-first for both blockers: 3 failed but 1 FAILED line (limit=exit code); _summary picked the cap line"}
{"t": null, "stamp": "none", "cmd": "VISIBILITY_HOME=/tmp/ciot2-runs uv run pytest scripts/tests/test_tests_reds.py scripts/tests/test_land_check.py::test_the_owner_tests_summary_shows_the_counts_line_a_red_run_printed -q", "exit": 0, "why": "green after passing tests_reds.RED_SHOWN and anchoring the owner-tests pattern to ^tests: / ^verify-changed: selected; 4 passed"}
{"t": null, "stamp": "none", "cmd": "uv run pytest scripts/tests/test_arm_trace.py -q (before the main() reorder)", "exit": 1, "why": "red-first for followup 3: exit 2 `base 'land/final5' is not a commit` in a checkout with only origin/land/final5"}
{"t": null, "stamp": "none", "cmd": "uv run pytest scripts/tests/test_arm_trace.py -q (after validating resolve_anchor's ref)", "exit": 0, "why": "28 passed, including the new CLI test"}
{"t": null, "stamp": "none", "cmd": "uv run pytest scripts/tests/test_projection_census_ci_ref.py -q", "exit": 0, "why": "new 37-line guard passes; mutated test_projection_census.py back to land/final5 -> 1 failed (`ran git merge-base HEAD land/final5`), restored"}
{"t": null, "stamp": "none", "cmd": "VISIBILITY_HOME=/tmp/ciot2-runs uv run pytest scripts/tests/test_tests_reds.py scripts/tests/test_tests_cmd.py -q", "exit": 0, "why": "19 passed after run_guarded keeps only the TAIL_BYTES tail; tests_cmd.py stays 276/276"}
{"t": null, "stamp": "none", "cmd": "uv run pytest scripts/tests/test_tests_reds.py scripts/tests/test_arm_trace.py scripts/tests/test_script_cli_imports.py scripts/tests/test_land_check.py scripts/tests/test_verify_changed*.py -q", "exit": 0, "why": "82 passed"}
{"t": null, "stamp": "none", "cmd": "uv run python scripts/rederive.py", "exit": 0, "why": "on the dirty post-merge tree: census 96 universe (land_check 586, tests_cmd 276 prints 7, tip-audit 92 = 27/5/15/45, orphan_lines 40051), EXPECTED 174 unchanged, reachable 305 -> 306; report/stamps skipped (dirty)"}
{"t": null, "stamp": "none", "cmd": "uv run pytest scripts/tests/test_projection_census.py -q (after census, before the doc quote)", "exit": 1, "why": "§3 land_check 583 != 586 and §6 tip-audit 91/27/5/15/44 != 92/27/5/15/45"}
{"t": null, "stamp": "none", "cmd": "uv run pytest scripts/tests/test_projection_census.py -q (after re-quoting §3/§6 and the sum)", "exit": 0, "why": "10 passed; doc now reads 85 + 85 + 92 + 44 = 306"}
{"t": null, "stamp": "none", "cmd": "uv run python scripts/rederive.py (clean tree at 96133e266)", "exit": 0, "why": "census/EXPECTED/reachable unchanged, report --check green, walls-refresh 4 of 4 re-read green (sabotage 47/47 BITE 163.6 s, proofs 17/17, scenarios 49, parity 76) and signed in tip_stamps.json; at the final tip the new worklog moved census's tip-audit record count to 93 (records 46), doc §6 re-quoted to 85+85+93+44=307, and sabotage re-read green at 9930ca9e1 (166.5 s) while the other 3 walls stayed at 96133e266"}
{"t": null, "stamp": "none", "cmd": "uv run python scripts/check_sizes.py --changed 34d5c55b4", "exit": 0, "why": "10 changed files, 0 over budget, 0 over ceiling; tests_cmd 276/276, test_projection_census 700/700 unchanged, 3 tiny files <50 lines exempt"}
{"t": null, "stamp": "none", "cmd": "uv run python scripts/static_delta.py --base 34d5c55b4", "exit": 0, "why": "PASS: 0 introduced in ruff format, pyrefly, check_sizes"}
{"t": null, "stamp": "none", "cmd": "uv run harness/bin/harness.py check --fail-on-seam --base 34d5c55b4", "exit": 0, "why": "no seam touches (gated doc change: one owner per fact)"}
{"t": null, "stamp": "none", "cmd": "make verify-changed BASE=34d5c55b4", "exit": 0, "why": "green at f17d64bb0 and again at a92ffc7eb: selected 19 of 831 (15 files ran), static 13.7 s + tests 248.3 s = 265.6 s, 250 passed / 0 failed / 1 skipped, peak 767 MB, exit 0; the 4000 MB cap was not hit"}
{"t": null, "stamp": "none", "cmd": "planted 3-failing-test probe through tests_cmd.main then land_check._summary", "exit": 1, "why": "real red: counts line `tests: 0 passed, 3 failed ... exit 1`, 3 FAILED nodeids, cap line and lake line after; _summary picked the counts line"}
{"t": null, "stamp": "none", "cmd": "make tip-audit ARGS=--require-tip", "exit": 1, "why": "69/70 green at a92ffc7eb on a clean tree, 0 of 4 walls STALE (sabotage 9930ca9e1, proofs/scenarios/parity 96133e266); only red is the lander's suite receipt evidence/suite_green.json (read at 99eede796)"}
{"t": null, "stamp": "none", "cmd": "make log-lint", "exit": 1, "why": "36 pre-existing tracked logs red (not this lane); this log carries the block, an observed opening row and command rows"}
```

## 1. Where I started, and why there
Took the brief, `docs/harness/HEAD.md`, `reviews/ci-owner-tests-red.json` (2 blockers, 5 followups)
and the lane worklog. The two blockers were one line each in the owners the review named:
`tests_cmd.py:259` passed the child's exit code as `limit` to `tests_reds.red_lines`, and
`land_check._summary`'s `\d+ of \d+` matched `tests_cap.cap_line`'s `for N of M file(s)` whenever
the lake had no recorded peak (the normal fresh-worktree/CI case). The merge onto `34d5c55b4`
conflicted in exactly the 5 predicted derived/state files; all lane logic merged clean.

## 2. The recon that paid, and the recon that did not
- **Paid (5 min):** reading `tests_reds.py` (45 lines) beside `tests_cmd.py:250-265` — the fix was
  choosing `tests_reds.RED_SHOWN` instead of `code`, not a redesign. The real-child test failed with
  exactly `1 == 3` FAILED lines, the reviewer's number.
- **Paid (3 min):** `land_check._summary`'s `found[-1]` plus the observed order of `tests_cmd`'s
  prints: counts line, FAILED lines, cap line, lake line. Adding the cap and lake lines to the old
  3-line fixture reddened immediately (`cap 4000 MB guessed ... (0.0 s)`).
- **Paid (2 min):** `run_guarded` held `list[str]` for the whole log. Replacing the list with a
  string tail slice `(held + line)[-tests_reds.TAIL_BYTES:]` saved one line and bounded memory in
  place, so `tests_cmd.py` stayed at **276/276** without a new module.
- **Did not need:** a temp-clone reproduction for followup 5. Stubbing `test_projection_census._git`
  to refuse the bare `land/final5` arg reds on a developer machine where the local branch exists;
  mutating the calls back to `land/final5` failed the new guard with the exact git argv.

## 3. Decisions, and what decided them
- **Pattern anchor vs. line preference.** Anchor the owner-tests treatment to
  `^tests: (?:\d+ passed|counts not recorded)|^verify-changed: selected \d+ of \d+` rather than
  trying to rank matches: the counts line must win wherever the cap/lake lines land.
- **Followup 4 in place, not split.** `TAIL_BYTES` already owns "how much of a child log to read",
  so `run_guarded` reuses it; splitting a 6-line helper into a new module would have added census and
  budget churn for no gain.
- **`arm_trace` validates the resolved anchor**, not `--base`: `resolve_anchor()` already prefers
  `origin/land/final5`; validating `opts.base` before it was the detached-checkout exit 2.

## 4. Dead ends, with their price
- `tests_cmd.py` line-length: the explicit `tests_reds.RED_SHOWN` line was 104 chars and the
  formatter would split it (+1 line over 276). Solved by binding `text` and merging the two trailing
  `print` calls into one `print(..., sep="\n")` (-1 line). Cost ~4 min.
- `test_tests_reds.py` grew to 53 lines (> the 50-line exemption boundary, which would move
  `PINNED_WRITTEN_50` in `test_check_sizes_write_tree`). Compressed the real-child test to 48 lines
  (one-line probe body, inline assert, dropped `from __future__`). Cost ~5 min.
- Writing `def t_bad_i()` one-liners collected 0 tests (pytest needs `test_*`); renamed to
  `test_b{i}` and kept the line under 100 chars.

## 5. What I could not find
No GitHub Actions run, same as the previous lane: the detached-clone behaviour is proved locally
with a stubbed `_git` guard and a real git tree, not on a runner. The suite receipt red in
`tip-audit --require-tip` is the lander's to write (`make land-suite` on the clean merged tip).

## 6. Where I waited
- 176.3 s of wall re-reads inside the second `rederive.py` (sabotage alone 163.6 s).
- 158.6 s `make verify-changed` (static 10.9 s + tests 144.7 s).
- ~10 s once in `make lane-start` capacity queue (other lanes' observe runs holding CPU).

## 7. What I would delete, and what I would keep
The defect in `_summary` was one unanchored alternative in a regex; kept the `whole suite` /
`no python changed` / `verify-changed: base` alternatives because real green/refusal outputs carry
them. Kept `tests_reds.py` as the sole owner of `RED_SHOWN` and `TAIL_BYTES`; `tests_cmd` now names
both rather than a magic bound.

## 8. What I would tell the next lane, in three lines
- If a regex picks "the last matching line", give it the real print order (counts line, FAILED lines,
  cap line, lake line) in the fixture; a 3-line fixture hides the bug.
- `tests_cmd.py` is at **276/276** and `test_projection_census.py` at **700/700**: save a line before
  you add one, or put the knowledge in `tests_reds.py` (<50 lines, exempt).
- A new test file over 50 lines moves `PINNED_WRITTEN_50` in `test_check_sizes_write_tree.py`;
  keeping guards ≤49 lines avoids re-pinning.

## 9. Estimates (tagged)
- Blocker fixes + followups: **evidenced** — owning tests 82 passed, `verify-changed` 250 passed /
  1 skipped, real planted red printed 3 FAILED lines and `_summary` picked the counts line.
- `run_guarded` memory bound: **evidenced** by code/type change and the 276-line count; peak wasn't
  re-measured on a whole-suite fallback (not run in a lane).
- CI runner ref set: **unevidenced** (no CI here); the stub guard models it.

## 10. Tools I did not use, and why
- `make land-suite` / `make verify-fast` / `make verify-full`: forbidden in a lane; the suite receipt
  is the lander's.
- Docker/OrbStack container: not needed — the two blockers were local-by-construction (fixture shape
  and a function argument); the CI ref behaviour is pinned by the new stub guard.

**Recorded after the fact from this log's own commands.** A verb the log never mentions is
marked unknown: the log cannot tell whether that verb was unneeded or simply unrecorded.

- `make find` — `not_known`: this row was derived from the log's own commands after the lane closed
- `make explain` — `not_known`: this row was derived from the log's own commands after the lane closed
- `make cost` — `not_known`: this row was derived from the log's own commands after the lane closed
- `make verdict` — `not_known`: this row was derived from the log's own commands after the lane closed
- `make lanes` — `not_known`: this row was derived from the log's own commands after the lane closed
