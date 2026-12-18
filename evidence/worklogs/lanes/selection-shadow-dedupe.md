# selection-shadow-dedupe — work log

**Wall clock:** 2026-12-16T22:18:00-05:00 → 2026-12-16T23:05:00-05:00 (~47 min)   **Commands:** 19 LOG rows (18 commands + the lane-start row)   **Guarded seconds:** verify-changed 83.7 s + 75.3 s, walls-refresh 111.8 s (measured)
**Tip at start:** f5d410729   **Tip at end:** ef2fccac1 (+ this worklog commit)   **Files touched:** 9

## LOG

```jsonl
{"t": "2026-12-16T22:48:03-05:00", "stamp": "observed", "why": "lane start"}
{"t": "~22:19", "stamp": "derived", "cmd": "git fetch origin; git merge-base --is-ancestor f5d410729 origin/land/final5", "exit": 1, "why": "confirm the brief's base is not in final5 — it is not, so base on lane/selection-record-default"}
{"t": "~22:21", "stamp": "derived", "cmd": "git coworktree add -b lane/selection-shadow-dedupe /tmp/wt-ssd lane/selection-record-default", "exit": 0, "why": "isolated worktree at f5d410729"}
{"t": "~22:22", "stamp": "derived", "cmd": "ls harness-local/agent-workflow/reviews/ | grep -i select", "exit": 0, "why": "the brief names reviews/selection-record-default.json — it does not exist; the brief's own 5 followups are the source"}
{"t": "~22:37", "stamp": "derived", "cmd": "uv run pytest scripts/tests/test_verify_changed_selection.py -q -k \"both_stage or non_lock or final_attempt or created_at_not_head_sha\"", "exit": 1, "why": "RED: both-stage run wrote 2 shadow rows; lock retry slept 8 times (5.4 s)"}
{"t": "~22:40", "stamp": "derived", "cmd": "git commit -m 'wip(lane): red tests …'", "exit": 0, "why": "red in history before the fix (2b59db1b3)"}
{"t": "~22:44", "stamp": "derived", "cmd": "uv run pytest scripts/tests/test_verify_changed_selection.py -q", "exit": 0, "why": "GREEN: 15 passed after moving _record_shadow to main(), skipping the final sleep, rewording docstrings"}
{"t": "~22:45", "stamp": "derived", "cmd": "uv run python /tmp/ssd-probe-kit/probe.py  (VISIBILITY_HOME=<tmp>/runs)", "exit": 0, "why": "both-stage temp-lake probe: SHADOW ROWS 1 (base f5d410729: 2) · COST ROWS 2 both ways"}
{"t": "~22:46", "stamp": "derived", "cmd": "uv run pytest scripts/tests/test_verify_changed_selection.py harness/tests/test_visibility_selector.py harness/tests/test_visibility_impact.py harness/tests/test_verification_workflow.py -q", "exit": 0, "why": "90 passed — the escape/selector/report neighbours are unaffected"}
{"t": "~22:47", "stamp": "derived", "cmd": "make verify-changed BASE=f5d410729", "exit": 2, "why": "static red twice: 2 E501 lines, then scripts/tests/test_verify_changed_selection.py 716 > 700 budget"}
{"t": "~22:49", "stamp": "derived", "cmd": "make verify-changed BASE=f5d410729", "exit": 0, "why": "GREEN after splitting tests: static 8.0 s + tests 72.8 s = 83.7 s · 16 of 823 test file(s) · 1 shadow row (292 nodeids)"}
{"t": "~22:50", "stamp": "derived", "cmd": "uv run python scripts/check_sizes.py --changed --base f5d410729", "exit": 0, "why": "5 changed file(s), 0 over budget, 0 over ceiling; selector.py 581/581 (unchanged from base)"}
{"t": "~22:50", "stamp": "derived", "cmd": "uv run python scripts/static_delta.py --base f5d410729", "exit": 0, "why": "PASS — 0 introduced in ruff/format/pyrefly/sizes"}
{"t": "~22:51", "stamp": "derived", "cmd": "make verdict BASE=f5d410729", "exit": 2, "why": "UNKNOWN: escalated — selector.py and verify_selection.py are on the lake declared list, so the verdict gate stands aside and names verify-fast (not run in a lane)"}
{"t": "~22:52", "stamp": "derived", "cmd": "make tip-audit ARGS=--require-tip", "exit": 2, "why": "65/68 at 9ef96365d — suite receipt (lander's), sabotage+scenarios stamps staled by my three edited inputs"}
{"t": "~22:55", "stamp": "derived", "cmd": "make walls-refresh", "exit": 0, "why": "sabotage green 43/43 guards bit (43 BITE) 106.4 s; scenarios green 49 cases 5.4 s; recorded at 8a5e6d488"}
{"t": "~22:58", "stamp": "derived", "cmd": "make tip-audit ARGS=--require-tip", "exit": 2, "why": "65/66 at ef2fccac1 · 0 of 4 wall(s) STALE · the one red is the lander's suite receipt (evidence/suite_green.json read at df63cdd2)"}
{"t": "~23:00", "stamp": "derived", "cmd": "make verify-changed BASE=f5d410729 (final commit ef2fccac1)", "exit": 0, "why": "green · static 8.3 s + tests 63.6 s = 75.3 s · 16 of 823 test file(s) · 1 shadow row, 292 nodeids"}
{"t": "~23:01", "stamp": "derived", "cmd": "uv run python scripts/check_sizes.py --changed --base f5d410729; uv run python scripts/static_delta.py --base f5d410729", "exit": 0, "why": "5 changed file(s) 0 over budget/ceiling; static_delta PASS"}
```

## 1. Where I started, and why there

Read the brief and `docs/harness/HEAD.md` first, then checked the base: `git merge-base --is-ancestor
f5d410729 origin/land/final5` → NO, so the worktree was cut from `lane/selection-record-default` at
f5d410729 exactly as the brief's first fallback said. Read the four owners before editing:
`scripts/verify_changed.py` (`_run_stage` → `_record_selection` → `_record_shadow`), `verify_selection.py`
(`_with_lake_write`, `record`, `record_shadow`), `selector.py` (`record_selection`, `compute_escapes`),
`impact_numbers.py` (`escape_report`) and the owning test file. **One premise of the brief was false:**
`reviews/selection-record-default.json` does not exist in `harness-local/agent-workflow/reviews/`
(only `blind-selection-edges*.json`, `selection-cost*.json`); the brief's own list of five followups was
enough, so this cost one `ls` and nothing else.

## 2. The recon that paid, and the recon that did not

- **Paid:** reading `escape_report`/`compute_escapes` (lines 494–580 of `selector.py`) — it queries
  `SELECT pr, selected_nodeids, created_at FROM selection_runs WHERE run_id = ?` and compares
  `runs.started_at` to `created_at`; `head_sha` is never read. That is what turned followup 3 from a
  wording guess into a fact, and produced the `created_at`-only join test.
- **Paid:** `grep -n "ceiling" scripts/check_sizes_delta.py` after the size red — the "1 over ceiling"
  was the same test file counted twice (budget and ceiling are both 700), and `selector.py` at 581/581
  was **not** over: the docstring rewrap kept the same 7 lines.
- **Paid:** the mutation check for followup 2 (temporarily replaced the `_is_lock_error` guard with
  "retry every exception + sleep"): the new non-lock test failed (1 failed, 14 deselected) — the
  surviving mutant is now killed, then restored from a copy.
- **Bought nothing (untimed):** `ctx_search` on the stored verify-changed output — the cut output was
  in the context store but the search only returned fragments; redirecting gate output to a log file
  and `tail`-ing it is cheaper.

## 3. Decisions, and what decided them

- **Fork: move `_record_shadow` to `main()` vs dedupe by `(head_sha, pr)`.** Chose the move: the
  shadow selection is a statement about the tree and diff, not a stage; a dedupe key would leave a
  second `select_tests` call (a second `sel-` id never written) and a rule to explain. Cost to
  reverse: one function call, one test.
- **Where exactly in `main()`:** right after the `with tempfile…` stages block, before `code = …` — so
  a static-red run records no shadow row (unchanged), a doc-only run records none (unchanged), and
  any run with ≥1 stage records exactly one, whatever the stage exit codes (unchanged from before).
- **File-level cost row stays per stage** (2 rows in the both-stage test assert it): each stage
  performed its own observed run, so its row is a different fact.
- **`_record_selection`/`_run_stage` lost the `base` parameter** — it was only ever forwarded to
  `_record_shadow`; one owner per fact.
- **Followup 2's bound:** skip the sleep after the final attempt (`if attempt + 1 < LOCK_ATTEMPTS`),
  `0.15 × (1+…+7)` = **4.2 s** instead of `0.15 × 36` = 5.4 s; comment and `LOCK_DELAY_S` note updated.
- **Test split:** the selection test file hit 716 of 700 lines. Split the lake-write/escape-scoring
  owner into `scripts/tests/test_selection_lake_write.py` (329 lines, 455 left) rather than trimming
  asserts or raising a budget.
- **Followup 4 sentence** placed in §2 beside the shadow-row paragraph and echoed in the
  `selection_runs` table row: "no dirty column — records `base_sha`/`head_sha` only; check
  `git_snapshots.dirty` before trusting a rate from a dirty tree."

## 4. Dead ends, with their price

- **`timeout 20 …` is not on this machine** (`/bin/bash: timeout: command not found`), 1 command; used
  the tool's own timeout instead. HEAD.md already names this trap.
- **Probe #1 wrote its lake to the shared macOS temp dir** (≈2 min lost): I set
  `VISIBILITY_HOME=<tmp>` so `lake_path() = run_root().parent / "visibility.duckdb"` landed at
  `/var/folders/.../T/visibility.duckdb`, where 3 rows from another lane's probe already sat — my
  6 rows were deleted from it by hand. **The trap: `VISIBILITY_HOME` names the *runs* dir; the lake is
  its parent.** The tests do it right (`tmp_path / "runs"`). Also: a script left in `/tmp` root is
  shadowed by another lane's `/tmp/struct.py` — put probes in their own subdirectory.
- **`make verdict` without `--base`** graded 1248 files (`db5085eb`, merge base with origin/main);
  with `BASE=f5d410729` it is 8 files but UNKNOWN (escalated: lake files).

## 5. What I could not find

`reviews/selection-record-default.json` (named by the brief) — searched the whole tree by filename
(`find . -name 'selection-record-default*'`: only the brief itself) and by the reviews directory
listing. A tool that printed the latest review row for a lane from `evidence/reviews.jsonl` would
have stopped the search in one command.

## 6. Where I waited

- `make verify-changed BASE=f5d410729`: 83.7 s (static 8.0 s + 16 test files 72.8 s), run twice for
  the two static reds (E501, then the size budget) — the second full run paid the suite again.
- `make walls-refresh` at `8a5e6d488`: **reported by the verb** as sabotage 144.5 s + scenarios 9.1 s
  (estimated), measured 106.4 s + 5.4 s = 111.8 s; both green, recorded in `scripts/tip_stamps.json`.
- `make verify-changed BASE=f5d410729` twice more (static-red fix, then the final commit): 83.7 s and
  75.3 s.

## 7. What I would delete, and what I would keep

- **Delete:** the sentence "escape scoring joins on `created_at`/`head_sha`" from the previous lane's
  `STATE.md` — a stale claim in a lane's own state file is the second home this repo reds elsewhere;
  STATE.md is rewritten here.
- **Keep:** the temp-lake both-stage probe shape (`VISIBILITY_HOME=<tmp>/runs`, stub
  `selector.select_tests`, `FakeRunner`) — it reproduces the defect in <1 s without a suite.

## 8. What I would tell the next lane, in three lines

1. `VISIBILITY_HOME` is the **runs** dir (`<tmp>/runs`), never `<tmp>` — otherwise the lake goes to
   `/var/folders/.../T/visibility.duckdb` and you have polluted another lane's probe lake.
2. A change to `harness/bin/tdt_test_visibility/selector.py` or `verify_selection.py` is on the
   verdict's lake list: `make verdict` says UNKNOWN/escalated by design — run `verify-changed` + the
   owning tests and report the escalation, do not start `verify-fast`.
3. `make tip-audit` will STALE the `sabotage`/`scenarios` walls when you edit those files; run
   `make walls-refresh` on a clean tree at the final commit (~154 s) before the audit.

## 9. Honest numbers

- Saved by the move (evidenced): one fewer `selection_runs` row and one fewer `selector.select_tests`
  call per both-stage run; `escape_report` counts the run once (probe: SHADOW ROWS 2 → 1).
- Saved by the final-sleep skip (evidenced by the test's `pytest.approx(4.2)`): 1.2 s per fully
  contended lake write (5.4 s → 4.2 s).
- Lost to dead ends (evidenced): ≈2 min on probe #1's shared-lake mistake; 1 `timeout` command;
  17 s of re-paid static stage on `verify-changed` (8.0 + 8.9).
- Tip audit before/after the walls refresh (evidenced): 65/68 · 2 walls STALE → 65/66 · 0 STALE;
  the re-read cost 111.8 s (wall-clock, §6).
- `unevidenced`: ≈10 min reading the fewest lines that could answer each question.

## 10. Tools I did not use, and why

- `make find` — not_used (the brief named the four files; reading them was cheaper).
- `make explain` — not_run (no new red gate; the two static reds printed their own fix).
- `make cost` — not_run (largest command was verify-changed at 83.7 s).
- `make verdict` — ran, **wrong_shape for this change** (UNKNOWN: escalated, lake list) → used
  `verify-changed` + owning tests + `check_sizes --changed` + `static_delta`.
- `make reds` — not_run (no unrelated red to triage).
- `make lanes` — not_run (single-lane worktree).
- `make verify-fast` / `verify-full` — not_run: HEAD.md forbids a wide gate in a lane; the verdict
  escalation names verify-fast, so that is a question for the owner (reported).
- `make land-suite` — not_run (the lander's; the brief says report the suite-receipt red, never run it).
- `make walls-refresh` — ran on the clean tree at `8a5e6d488`: sabotage 43/43 BITE (106.4 s) and
  scenarios 49 cases (5.4 s), both green; `make tip-audit ARGS=--require-tip` then read 65/66 with
  only the lander's suite receipt red and 0 of 4 walls stale.
