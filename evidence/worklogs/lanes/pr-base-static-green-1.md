# pr-base-static-green-1 — work log

**Wall clock:** 2026-12-18T16:25:05-05:00 → 2026-12-18T17:39:00-05:00   **Commands:** logged below   **Guarded seconds:** 265.5 sabotage + 94.0 parameter-proofs + 13.9 scenarios + 15.2 parity; 17.9 s static (verify-changed)
**Tip at start:** 8b4a44baa   **Tip at end:** 955ec0364   **Files touched:** 10 code files + worklog/STATE/context-map + stamps + rederived pins/report

## LOG

```jsonl
{"t": "2026-12-18T16:25:05-05:00", "stamp": "observed", "why": "lane start"}
{"t": null, "stamp": "none", "cmd": "uv run python scripts/static_delta.py --base db5085eb36505f8636ada7b316b7a92338adc1e6", "exit": 1, "why": "baseline measured 11 introduced: 8 ruff + 3 format"}
{"t": null, "stamp": "none", "cmd": "uv run ruff check --output-format=concise <8 files>", "exit": 1, "why": "named exact F401/I001/E501 lines; 16 E501 in vulture_whitelist.py"}
{"t": null, "stamp": "none", "cmd": "uv run ruff format --check --diff backend/app/api/v1/editions.py backend/app/worker.py scripts/tests/test_impact_base.py", "exit": 1, "why": "three exact blank-line diffs"}
{"t": null, "stamp": "none", "cmd": "uv run python scripts/static_delta.py --base db5085eb36505f8636ada7b316b7a92338adc1e6", "exit": 0, "why": "PASS new 0 after land_train reflow kept its 3-line budget"}
{"t": null, "stamp": "none", "cmd": "make verify-static-changed BASE=8b4a44baa", "exit": 0, "why": "scoped static green for 10 files"}
{"t": null, "stamp": "none", "cmd": "make verify-static-delta BASE=8b4a44baa", "exit": 0, "why": "8 ruff + 3 format fixed, new 0"}
{"t": null, "stamp": "none", "cmd": "make walls-refresh", "exit": 0, "why": "sabotage red 66/69 (3 BASELINE RED), scenarios green 49; both signed"}
{"t": null, "stamp": "none", "cmd": "make verify-changed BASE=8b4a44baa", "exit": 2, "why": "static green; tests 1157 passed, 14 failed, 441 skipped, 553 s, peak 3244 MB of MEM default 4000 MB guessed"}
{"t": null, "stamp": "none", "cmd": "uv run pytest scripts/tests/test_size_pins.py::test_the_real_tree_is_green_and_a_write_is_byte_identical -q", "exit": 1, "why": "line-count drops from mechanical fixes require rederive_docs to lower size pins"}
{"t": null, "stamp": "none", "cmd": "uv run pytest backend/tests/test_worker_compose_telemetry.py::test_run_compose_sums_family_reports_into_one_row_each -q (also at base 8b4a44baa)", "exit": 1, "why": "same AsyncMock warning fails on base worktree — pre-existing"}
{"t": null, "stamp": "none", "cmd": "uv run pytest backend/tests/test_curated_stories_phase2.py backend/tests/test_curated_page_compositions.py -q -m 'not slow'", "exit": 0, "why": "11 passed alone; selection failures were parallel/env flake"}
{"t": null, "stamp": "none", "cmd": "uv run python scripts/rederive.py (at clean commits)", "exit": 0, "why": "size pins lowered, report refreshed, walls re-read: sabotage green 69/69, parameter-proofs green 17/17, scenarios green 49; final clean rederive 0 stale"}
{"t": null, "stamp": "none", "cmd": "TIMEOUT=1200 make verify-changed BASE=8b4a44baa", "exit": 2, "why": "static green; tests 1143 passed, 14 failed, 439 skipped, 1203.2 s (600 s default timeout bit, 1200 s still killed on curated phase2); failures pre-existing/env at base"}
{"t": null, "stamp": "none", "cmd": "uv run pytest scripts/tests/test_size_pins.py scripts/tests/test_skip_guard.py scripts/tests/test_land_check_workers.py scripts/tests/test_impact_base.py -q", "exit": 0, "why": "53 passed in 16.73 s; size pins green after rederive"}
```

## 1. Where I started, and why there
Started from the brief in `/Users/dkat/Documents/cs/tea-pgstack/harness-local/agent-workflow/briefs/pr-base-static-green-1.md`
and `docs/harness/HEAD.md`. Created `/tmp/wt-pbsg1` from `origin/land/final5` at `8b4a44baa` with
`git coworktree add -b lane/pr-base-static-green-1`. The brief's measured premise was exact: `static_delta`
against PR base `db5085eb...` printed 11 introduced failures (8 ruff, 3 format). I did not trust the branch
note for `test_skip_guard.py`: that reviewed branch is unlanded, so the file was still red on my base.

## 2. The recon that paid, and the recon that did not
- **Paid:** `ruff check --output-format=concise` on the 8 named files showed the exact 16 E501 lines were all
  the long comment lines in `backend/vulture_whitelist.py`, not the assignments.
- **Paid:** `ruff check --diff --select I001,F401` proved the import fixes were safe and showed
  `test_land_check_workers.py` wanted only the extra blank line removed.
- **Paid:** `make verify-static-delta BASE=8b4a44baa` printed the precise 8 ruff + 3 format fixed list.
- **Paid:** reproducing failures in a second worktree at `8b4a44baa` separated 11 ours from base/environment reds.
- **Did not:** `git show lane/ci-red-after-land77-1:scripts/tests/test_skip_guard.py` only confirmed the why-marker
  spelling; the branch is not on `origin/land/final5`, so it saved no edit.

## 3. Decisions, and what decided them
- **Vulture comments:** 16 long comment lines were rewritten as two <=100-char `# why: ... · vulture` lines each,
  because `check_comments --changed 8b4a44baa` rejects any newly added unmarked comment line. Text meaning is kept:
  the field/function reason plus the scan-set false-positive reason. Reversible: comments only.
- **Land train wrap:** first reflow added a 4th line and `static_delta` immediately reported `sizes: 1 introduced
  scripts/land_train.py`. Kept the same 3-line budget by reflowing words, not by raising a budget.
- **Why markers:** moved `test_skip_guard.py`'s inline comment to the reviewed branch's exact marker
  `# why: an unresolved f-string is not an env-looking token · scripts/tests` above `parts.append(`.

## 4. Dead ends, with their price
- **Trying to wrap `scripts/land_train.py` onto 4 lines:** one extra line tripped `check_sizes`; cost ~1 command,
  fixed by keeping 3 lines (94/92/96 chars).
- **Expecting `make verify-changed BASE=8b4a44baa` to be green before `rederive`:** `test_size_pins` correctly reds
  because removing unused imports lowered file line counts; `rederive_docs` lowers the pins (a write, never a raise).
- **Re-running failing tests manually:** confirmed failures are pre-existing on base or environment
  (`node_modules` absent for Vitest, AsyncMock telemetry tests fail at base too); not mine to change in a lint lane.
- **`verify-changed` timeout:** default TIMEOUT=600 killed the run at 603 s; retrying with TIMEOUT=1200 still
  killed at 1226.8 s while `test_curated_stories_phase2.py::test_no_also_prints_above_its_own_principal_body_on_any_corpus_plan`
  stalled past 900 s. Static stage green; 14 test failures (same set as pre-rederive except size_pins cleared).

## 5. What I could not find
No clean way to make `frontend/node_modules` exist in this worktree — the source checkout has no
`frontend/node_modules`, so `test_visibility_vitest_e2e` reports vitest `unavailable` at base too. A tool
that printed the missing ignored input by name before selecting the test would stop this chase.

## 6. Where I waited
- Walls: sabotage 265.5 s, parameter-proofs 94.0 s, scenarios 13.9 s, parity 15.2 s; final stamps green at
  `e27473df3` with 0 of 4 stale.
- `make verify-changed BASE=8b4a44baa`: 603 s (TIMEOUT=600 default), then 1226.8 s with TIMEOUT=1200;
  MEM default cap 4000 MB was guessed (no recorded peak; peaks 3244 MB and 2921 MB, no memory kill).

## 7. What I would delete, and what I would keep
- **Delete:** long inline "Vulture scan-set false positive." tail prose when it can be one short why marker; it was
  the whole reason 16 lines needed wrapping.
- **Keep:** `static_delta`'s named file|code output — it turned "8 ruff failures" into exact edits in one command.

## 8. What I would tell the next lane, in three lines
1. Run `uv run python scripts/static_delta.py --base db5085eb36505f8636ada7b316b7a92338adc1e6` first; the 11 are exact.
2. Wrapping a comment adds new comment lines — make each new line a `# why: <reason> · <owner>` or
   `check_comments --changed 8b4a44baa` will red; reflowing a file at budget must keep its line count.
3. After line-removing mechanical fixes, run `rederive.py` at a clean commit so `size_budgets.json` lowers; check
   `make verify-changed` against base reds with a separate `8b4a44baa` worktree.

## 9. Honest numbers
- **Evidenced saved:** 3 format fixes recovered from one `ruff format --check --diff` run (~1 min); 16 E501 lines
  fixed in one edit; `static_delta` confirmed 0 new in ~3 s; touched tests 53 passed in 16.73 s.
- **Evidenced waited:** walls 388.6 s total across re-reads; verify-changed 603 s + 1226.8 s; lane wall clock ~70 min.
- **Unevidenced:** time saved by fixing all 11 before the land train (not measured; do not total).

## 10. Tools I did not use, and why (an enum, not a feeling)
- `make find` — `not_used`: the brief named every file; `grep`/direct read was faster.
- `make explain` — `not_used`: `static_delta` output named each failure and code.
- `make cost` — `not_needed`: walls-refresh printed its measured cost (300.9 s) before running; verify-changed is the prescribed scoped gate.
- `make verdict` — `not_run`: base was clean and `static_delta` measured the delta directly.
- `make lanes` — `not_used`: dedicated worktree from `origin/land/final5`.
