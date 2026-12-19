# perf-loop-a-stages-pass3 — work log

**Wall clock:** 2026-12-17T00:58-05:00 (worktree created) → 2026-12-17T01:27-05:00 (~28 min)
**Commands:** ~65   **Guarded seconds:** verify-changed 103.8 s + 222.4 s (static 8.3 + 7.7, tests 91.2 + 210.7 incl. capacity waits), walls re-read 334.6 s (parameter-proofs 318.5 + scenarios 6.1 + parity 10.0), owning sets 2.94 s + 3.39 s, mutations ~1.5 s total
**Tip at start:** `0b72cfedc` (`lane/perf-loop-a-stages-pass2`)   **Tip at end:** see `git log -1`   **Files touched:** 12 code/doc + concepts + worklog/STATE + derived

## LOG

```jsonl
{"t": "2026-12-17T00:58-05:00", "stamp": "derived", "why": "lane start"}
{"t": "2026-12-17T00:58:43-05:00", "stamp": "observed", "cmd": "git coworktree add -b lane/perf-loop-a-stages-pass3 /tmp/wt-pla3 lane/perf-loop-a-stages-pass2", "exit": 0, "why": "base: pass2 not an ancestor of origin/land/final5 @ 90565a148"}
{"t": null, "stamp": "none", "cmd": "rg -n 'File: reviews/perf-loop-a-stages-pass2.json'", "exit": 0, "why": "brief path reviews/ is not on this tree; the review lives at harness-local/agent-workflow/reviews/perf-loop-a-stages-pass2.json"}
{"t": null, "stamp": "none", "cmd": "uv run pytest harness/tests/test_visibility_report_compose_families_reap.py backend/tests/test_worker_ingest_telemetry.py scripts/tests/test_size_near_budget.py -q (red tests first)", "exit": 1, "why": "red: reap n=2 each (250 ms / 295 p95 / 50 % vs n=1 300 / 60 %); ingest-off reads [0.0, 0.0]; near-budget has no 100 % note"}
{"t": "2026-12-17T01:09:03-05:00", "stamp": "observed", "cmd": "git commit wip(lane): red tests ... (e48e1d7b8)", "exit": 0, "why": "red in history inside 10 min"}
{"t": null, "stamp": "none", "cmd": "uv run pytest harness/tests/test_visibility_report_compose_families_reap.py backend/tests/test_worker_ingest_telemetry.py scripts/tests/test_size_near_budget.py -q (after fixes)", "exit": 0, "why": "3 passed"}
{"t": null, "stamp": "none", "cmd": "uv run python scripts/check_sizes.py --write backend/tests/test_worker_ingest_telemetry.py harness/tests/test_visibility_report_compose_families_reap.py", "exit": 0, "why": "record new 73-line test budget and lower reap budget 57 -> 53"}
{"t": null, "stamp": "none", "cmd": "uv run pytest <owning set: ingest/compose telemetry, stages, defaults, source, ingest, worker bootstrap, compose-families + reap, size near budget, check_sizes_write_tree> -q", "exit": 0, "why": "45 passed in 2.94 s"}
{"t": null, "stamp": "none", "cmd": "mutation A: drop DISTINCT ON/ORDER BY from family_rows in families.py", "exit": 1, "why": "reap test FAILED: n=2, median 250, p95 295, share 50 %"}
{"t": null, "stamp": "none", "cmd": "mutation B: SourceSpans.source/source_stage always bind the emitter", "exit": 1, "why": "test_run_ingest_without_telemetry_never_reads_the_source_clock FAILED: [0.0, 0.0] == [] (sanity passed)"}
{"t": null, "stamp": "none", "cmd": "mutation C: worker_refresh.py:104 and services/refresh.py:87 read time.monotonic() unconditionally", "exit": 1, "why": "ingest-off FAILED: [0.0] == [] (the started read alone is load-bearing)"}
{"t": null, "stamp": "none", "cmd": "mutation D: revert the 100 % note in check_sizes.py near-budget line", "exit": 1, "why": "test_size_near_budget FAILED: '100 % is normal' not in out (1 failed, 2 passed)"}
{"t": "2026-12-17T01:12:47-05:00", "stamp": "observed", "cmd": "git commit fix(telemetry,reports): ... (2ef06c77e)", "exit": 0, "why": "code + tests + docs + budgets + pins"}
{"t": "~2026-12-17T01:13-05:00", "stamp": "derived", "cmd": "make verify-changed BASE=0b72cfedc", "exit": 0, "why": "green: 59 test files selected, 672 passed, 0 failed, 90 skipped, 103.8 s; capacity wait 16 s on other lanes"}
{"t": null, "stamp": "none", "cmd": "uv run python scripts/check_sizes.py --changed 0b72cfedc", "exit": 0, "why": "10 changed files, 0 over budget, 0 over ceiling; new 100 % note printed on near-budget lines"}
{"t": null, "stamp": "none", "cmd": "make verify-static-delta BASE=0b72cfedc", "exit": 0, "why": "PASS: ruff/format/pyrefly/sizes 0 introduced, 0 pre-existing"}
{"t": null, "stamp": "none", "cmd": "uv run harness/bin/harness.py check --fail-on-seam --base 0b72cfedc", "exit": 0, "why": "no seam touches; doc change advisory only"}
{"t": null, "stamp": "none", "cmd": "uv run python scripts/concepts.py --write", "exit": 0, "why": "1177 shared from 2636; _run_ingest consumer row 2 -> 3"}
{"t": null, "stamp": "none", "cmd": "uv run python scripts/rederive.py (run 1, clean tree)", "exit": 0, "why": "census 95 updated; EXPECTED 170/reachable 305 unchanged; report+stamps skipped (census write dirtied the tree)"}
{"t": null, "stamp": "none", "cmd": "git commit chore(derive): census after lane worklog (bc86bd330)", "exit": 0, "why": "census tip-audit total 70 -> 71, records 31 -> 32"}
{"t": "~2026-12-17T01:21-05:00", "stamp": "derived", "cmd": "uv run python scripts/rederive.py (run 2, clean tree at bc86bd330)", "exit": 0, "why": "census/EXPECTED/reachable unchanged; report --check green; walls re-read: parameter-proofs green 318.5 s (17/17), scenarios 6.1 s (49 cases), parity 10.0 s (76 passed); tip_stamps recorded"}
{"t": "2026-12-17T01:22-05:00", "stamp": "observed", "cmd": "git commit chore(walls): ... (bc86bd330 -> ec02cc405)", "exit": 0, "why": "tip_stamps.json committed"}
{"t": null, "stamp": "none", "cmd": "make tip-audit ARGS=--require-tip", "exit": 2, "why": "65/66 pass, 1 red = suite_green.json stale (lander's; land-suite NOT run), 0 of 4 walls STALE at ec02cc405"}
{"t": "2026-12-17T01:22:56-05:00", "stamp": "observed", "cmd": "make verify-changed BASE=0b72cfedc (final code+derived tip)", "exit": 0, "why": "green: 59 files, 672 passed, 0 failed, 90 skipped, static 7.7 s + tests 210.7 s = 222.4 s (capacity wait ~140 s)"}
{"t": null, "stamp": "none", "cmd": "uv run pytest <owning 45-test set> -q (final tip)", "exit": 0, "why": "45 passed in 3.39 s"}
{"t": null, "stamp": "none", "cmd": "uv run python scripts/check_sizes.py --changed 0b72cfedc / seam check / make verify-static-delta BASE=0b72cfedc (final tip)", "exit": 0, "why": "10 changed files 0 over budget/ceiling; no seam touches; static_delta PASS 0 introduced"}
```

## 1. Where I started, and why there

Read the brief, `docs/harness/HEAD.md` (in full via `ctx_execute` after the read cut), and the pass2 review.
Confirmed `lane/perf-loop-a-stages-pass2` is **not** an ancestor of `origin/land/final5` (`90565a148`), so the base
is pass2 @ `0b72cfedc` and no merge was needed. Two premises needed correcting at the top:

- **`reviews/perf-loop-a-stages-pass2.json` is not on this tree**; the file is
  `harness-local/agent-workflow/reviews/perf-loop-a-stages-pass2.json` (gitignored, like all review material). Read it there.
- **Followup 2's premise was narrower than the code.** Besides `worker_refresh.py:135` (inside `if on_source is not
  None`), `worker_refresh._fetch_one` line 104 and `services/refresh.refresh_profile_sources.one` line 87 read
  `time.monotonic()` unconditionally for the same telemetry-only duration. Returning `None` from `source`/`source_stage`
  alone left the off path reading one tick per wrapper; both start reads are now conditional on `on_source is not None`.

## 2. The recon that paid, and the recon that did not

- **`reviews/.../perf-loop-a-stages-pass2.json`** — paid: named each followup, the exact SQL, line 135, and the 52/52
  `families.py` budget; the review's measured `n=3` example became the fixture.
- **`scripts/size_budgets.json` + `scripts/tests/test_check_sizes_write_tree.py`** — paid: every file ≥ 50 lines has
  budget == current size; `--write` dry-run requires the table to equal current sizes, so a shrunk file (reap 57 → 53)
  must be `--write`'d too or the pin test fails, and a new ≥ 50 file (the ingest test, 73) joins the written-name pin
  (`67d94167…` → `74104087…`). Recompute both hashes over `sorted(entries ≥ 50)`.
- **`worker_refresh.py` / `services/refresh.py` line reads** — paid: found the two unconditional `started = ...`;
  the mutation that restores only those reds the off test with `[0.0]`.
- **`worker_source_telemetry.py` 48-line count** — paid: it was under the 50-line small-file exemption; keeping it
  ≤ 49 avoided touching the size-budget table for it (final 47 after ruff format joined `_emit_stage`).
- **did not pay:** guessing fixture compaction with `dict(...)` — ruff `C408` rejected it; a literal across two lines
  with `source_id=""` in the `insert_row` call did what I wanted in 3 lines.

## 3. Decisions, and what decided them

- **Followup 1 dedupe: `DISTINCT ON (s.job_id, s.stage) … ended_unix_ms DESC` inside `family_rows`.** Rejected
  restricting family rows to the chosen compose span's `ended_unix_ms`: the worker writes the `compose` span and the
  family rows back to back, so their timestamps differ in a real lake and an equality join would drop real rows. Per
  `(job_id, stage)` latest is the attempt's row; ties are impossible by the lake PK `(job_id, stage, source_id,
  ended_unix_ms)`. The window's `DISTINCT ON (job_id)` is unchanged. `families.py` ends at exactly 52/52 (compacted
  `window_median` onto one line to pay for the extra `family_rows` line). Reversal cost: small (SQL only).
- **Followup 2 fix: `SourceSpans.source`/`source_stage` are `None` with no recorder, as `JobTelemetry.sink` is**, plus
  conditional `started` reads. Rejected gating in `_run_ingest` alone: `worker._run_compose`'s refreshing branch passes
  the same callbacks (`worker.py:376-382`), and fixing at the owner covers both without growing `worker.py` (507/511).
  Reversal cost: small; second caller (`_run_compose`) gets the fix for free.
- **Followup 3 note: gate output sentence + `check_sizes_write.py` docstring.** `check_sizes.py` is 439/439, so the
  sentence replaced the tail of the existing near-budget print line (≤ 100 cols) instead of adding a line; the `--write`
  owner's docstring carries the rule. Reversal cost: none. **The pass-1 followup 5 alarm was a misread**:
  `--write` records `budget == size` for every file ≥ 50 lines, so 100 % of budget with 0 lines left is the normal
  state of every recorded row, not a lane's tight headroom.
- **Test placement:** new `backend/tests/test_worker_ingest_telemetry.py` (73 lines, budget recorded) instead of growing
  the 172/172 compose telemetry file or the 454/454 defaults file. Reversal cost: low; split later if it grows.
- **`docs/testing-visibility.md` §3b** names the per-family dedupe ("latest span and each family's latest row, counting
  the job once"); design doc untouched per brief scope.

## 4. Dead ends, with their price

- **First test helper returned `MagicMock()` from `__aenter__`**; `await session.commit()`/`rollback()` raised
  `TypeError: object MagicMock can't be used in 'await' expression` and both new tests failed for the wrong reason.
  Fixed to `AsyncMock()` in `__aenter__`; ~1 command, < 1 min.
- **`dict(...)` for `_span` columns** in the reap fixture reddened `ruff check` with `C408`; rewrote as a literal with
  `source_id=""` moved to the `insert_row` call; ~1 command.
- **New ingest test first draft was 73 lines after ruff format** (the positional `_run_ingest` call exploded to 11
  lines): tried to keep it under 50 lines, but the session/source/run_ingest mocks do not fit; accepted a recorded
  73-line budget and updated the pins instead (same pattern as pass2's new 172-line test).

## 5. What I could not find

- **The brief's `reviews/<lane>.json` path does not exist at the repo root**; every review lives under
  `harness-local/agent-workflow/reviews/`. A one-line note in the brief template would stop the next lane's first
  `read` failing (cost one command here).
- **No tool prints the end-to-end list of "which files must be `--write`'d after this edit"**; the rule is spread over
  `check_sizes_guard.py`, `check_sizes_paths.py` and the 50-line pin test. `check_sizes --changed` named the over-budget
  files but not the shrunk-budget mismatch; only `test_check_sizes_write_tree` caught the 57 → 53 row.
- What would have stopped the search: a single `--write --dry-run` output naming "would lower reap 57 → 53; would add
  ingest test 73" before the edit.

## 6. Where I waited

- `make verify-changed BASE=0b72cfedc` **103.8 s** (static 8.3 s + 59 test files / 672 passed / 90 skipped 91.2 s),
  including **~16 s capacity wait** while two other lanes held cpu 4/4 (`parameter_proofs`, `observe run verify-changed`).
- `make verify-changed BASE=0b72cfedc` (final tip) **222.4 s** (static 7.7 s + tests 210.7 s): the child tests took 72 s
  and the gate waited ~140 s on the shared cpu pool (`capacity: waiting ... / 900 s` lines).
- `rederive.py` run 2 walls re-read **334.6 s**: parameter-proofs green **318.5 s** (was measured 95.1 s at an older
  tree), scenarios **6.1 s** (49 cases), parity **10.0 s** (76 passed); then `tip-audit` 65/66 exit 2.
- Owning 45-test set: 2.94 s then 3.39 s. Static delta / seam gate / check_sizes: each a few seconds. Mutations: ~1.5 s total.
- No DB, compose, or lock waits.

## 7. What I would delete, and what I would keep

- **Delete:** the two unconditional `started = time.monotonic()` reads in `worker_refresh._fetch_one` and
  `services.refresh.one` (now conditional on `on_source is not None`); they existed only to feed a callback that may
  not exist.
- **Keep:** the gate's near-budget `100 % is normal (a budget equals its size)` line. It is the one place a lane reads
  its changed-file headroom and the one place the pass-1 alarm was born; it costs no extra line.

## 8. What I would tell the next lane, in three lines

1. Run `uv run python scripts/check_sizes.py --changed <base>` before editing; every ≥ 50 file's recorded budget equals
   its size, and `--write` refuses a raise — split or stay under it. After any shrink or new ≥ 50 file run `--write`
   on exactly those paths and recompute both hashes in `scripts/tests/test_check_sizes_write_tree.py`.
2. `JobTelemetry.sink`, `SourceSpans.source` and `SourceSpans.source_stage` are `None` with no recorder; a test for a
   telemetry-off clock patches the timer's own module namespace (`stage_timer.time`, `worker_refresh.time`,
   `services.refresh.time`) and always adds a listening sanity.
3. The review JSON is at `harness-local/agent-workflow/reviews/<lane>.json`, not `reviews/`; and `make reds` took 19 min
   with no output in pass2 — use `make verdict`/owning tests instead.

## 9. Honest numbers

- **Saved, evidenced:** red-first fixture/mutation loop caught all three defects before any production edit; the
  `--write` / pin mismatch was found by running the dry-run pin test once (2 s) instead of at the tail; ~10 min
  `unevidenced`.
- **Lost, evidenced:** the MagicMock session helper rewrite (~1 min) and `C408` rewrite (~1 min); trying to squeeze the
  ingest test under 50 lines before accepting a 73-line budget (~3 min `unevidenced`).
- **Not measured:** no live Postgres/worker run; report SQL exercised on DuckDB lakes through `seedutil.seed_conn` as
  fixtures. `make verdict` not run (brief did not list it; `reuse pass2` note says stacked lanes read UNKNOWN).

## 10. Tools I did not use, and why

- `make find` — `not_used`: the review and brief named every file/followup.
- `make explain` — `not_used`: no unexplained red gate; `check_sizes_guard.py` docstring stated the write rule.
- `make cost` — `not_needed`: longest command was `verify-changed` at 103.8 s, peak 495 MB reported by make.
- `make verdict` — `not_run`: not in this brief's check list; pass2 already recorded the stacked-lane UNKNOWN
  escalation (worker.py concurrency, families.py lake).
- `make lanes` — `not_used`: own worktree, no shared-checkout edits.
- `make land-suite` — `not_run` by brief (lander's; stale suite receipt is the expected 1 tip-audit red).
- `make verify-fast` / `verify-full` — `not_run`: a lane never starts them; used `verify-changed`, static delta, seam
  gate and owning tests.
- `make reds` — `not_run`: pass2 paid ~19 min for no output.
- `make verify-docs` — `not_run`: `verify-static-changed` ran doc headings/freshness/vocab inside verify-changed.
