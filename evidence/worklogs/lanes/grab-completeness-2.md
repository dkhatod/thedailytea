# grab-completeness-2 — work log

**Wall clock:** 2026-12-17T12:15:00-05:00 → 2026-12-17T13:05:00-05:00 (open)   **Commands:** 45   **Guarded seconds:** unknown
**Tip at start:** 34d5c55b4 (+ merge lane/refresh-decisions-1 @ 0b368a6c6)   **Tip at end:** f1b7c00e1   **Files touched:** 69

## LOG

```jsonl
{"t": "2026-12-17T12:15:00-05:00", "stamp": "observed", "why": "lane start"}
{"t": "~12:15", "stamp": "derived", "cmd": "git coworktree add -b lane/grab-completeness-2 /tmp/wt-gc2 origin/land/final5 && git merge lane/refresh-decisions-1", "exit": 0, "why": "worktree + stack merge; conflicts in census.py/census_classes/view/tip_stamps/projection doc resolved, generated pins re-derived"}
{"t": null, "stamp": "none", "cmd": "uv run pytest backend/tests/test_refresh_defer_window.py (new)", "exit": 1, "why": "red: window_for_moments/deferral_plan missing, MIN_WINDOW_S clamped 5 min to 1 h"}
{"t": null, "stamp": "none", "cmd": "TEST_DATABASE_URL=.../dailytea_gc2_test pytest backend/tests/test_refresh_defer_window_db.py (old refresh_defer.py restored)", "exit": 1, "why": "red on the forgetting-feed stub: next_fetch_at 12:05:30 outlived the 150 s window"}
{"t": null, "stamp": "none", "cmd": "TEST_DATABASE_URL=... pytest backend/tests/test_refresh_defer_window_db.py", "exit": 0, "why": "green: Post 5 arrives, sha-equal to the never-cut control"}
{"t": null, "stamp": "none", "cmd": "uv run pytest backend/tests/test_story_budget.py test_plugin_youtube.py test_plugin_rss.py test_plugin_substack.py (new assertions)", "exit": 1, "why": "red: accounting keys absent, duration_owed absent, paged feed/archive cursor unread"}
{"t": null, "stamp": "none", "cmd": "TEST_DATABASE_URL=... pytest backend/tests/test_grab_completeness_db.py", "exit": 0, "why": "budget drain 2/run: pending 4,2,0; states pending,pending,ok; hashes equal to unbudgeted run (after fixing accounting carry-over)"}
{"t": null, "stamp": "none", "cmd": "uv run python scripts/check_sizes.py --changed --base 34d5c55b4", "exit": 1, "why": "14 over budget incl. 5 over ceiling — split modules/tests by responsibility"}
{"t": null, "stamp": "none", "cmd": "uv run python scripts/check_sizes.py --changed --base 34d5c55b4", "exit": 0, "why": "64 changed, 0 over budget, 0 over ceiling (2 named debt files at budget)"}
{"t": null, "stamp": "none", "cmd": "uv run python scripts/static_delta.py --base 34d5c55b4", "exit": 0, "why": "PASS after ruff/format/pyrefly fixes"}
{"t": null, "stamp": "none", "cmd": "uv run python scripts/rederive.py (clean at 061db8cb0)", "exit": 0, "why": "census 97/89; reachable 306; report updated; walls re-read (sabotage 46/47 red, parameter-proofs 17/17, scenarios 49, parity 76) total 176 s then 143 s"}
{"t": null, "stamp": "none", "cmd": "make impact-base BASE=34d5c55b4", "exit": 0, "why": "cannot attribute: plugins opened by path -> verify-changed would fall back to verify-fast (forbidden in a lane); used owning tests + static + sizes + seam instead"}
{"t": null, "stamp": "none", "cmd": "uv run python scripts/tip_audit.py --require-tip", "exit": 1, "why": "70/71? only RED = suite receipt stale (the lander's); four walls ok (sabotage red read, others green read)"}
{"t": null, "stamp": "none", "cmd": "uv run pytest (33 files, fast) + TEST_DATABASE_URL pytest (8 files, slow)", "exit": 0, "why": "279 fast + 40 slow passed; one pin follow-up (type-ignore ratchet 385, stale pyrefly row) fixed"}
```

## 1. Where I started, and why there

The brief stacked on `lane/refresh-decisions-1` @ 0b368a6c6 (deferral/budget lane). I merged it
onto `origin/land/final5` @ 34d5c55b4; conflicts were generated/derived (census.py/census_classes,
projection doc, view budget, tip_stamps, STATE). Census takes HEAD's package import
(`evidence.projection.census_classes`) with the union of classes (+`grab_probe`); the projection
doc and view budget were re-quoted from the regenerated census.

Recon that paid: `grab-completeness-scout` §2/§9/§10 and the refresh-decisions study named every
cap and its lossless shape, so item 5 was a diff against a table, not a re-discovery. The
red-first order was: (1) source-level deferral bound, (2) caps/accounting/state, (3) backfill,
(4) scorecard, then the size splits.

## 2. The recon that paid, and the recon that did not

- **Paid:** reading `refresh_defer.py`/`source_defer.py` + `story_pending.py` before touching
  the window formula. `story_pending.window_for_moments` clamped at 1 h, which made a 150 s feed
  look like an hour and never bound the source deferral; lowering the floor to 1 min was the fix.
- **Paid:** a Postgres slow test with a clock-driven stub feed (`test_refresh_defer_window_db.py`).
  It caught the stacking consequence I would have missed: a red-first rerun on the old
  `refresh_defer.py` printed `next_fetch_at 12:05:30 outlives the 150 s window` exactly.
- **Paid:** the budget-drain differential caught `accounting` being persisted in plugin state and
  carried into the next run (run 3 reported run 1+2's skipped count, `skipped_by_budget=6` on a
  zero-skip run). Fix: ingest drops stored `accounting` before calling the plugin; accounting is
  per run.
- **Did not pay:** `make verify-changed` cannot be run here: `make impact-base` names the rung
  (plugins opened by path → whole-suite fallback = `verify-fast`, forbidden in a lane).
- **Did not pay:** `rederive` on a tree whose `sabotage` stamp is red: `refresh` re-reads a red
  wall whenever `stamp.sha != HEAD`, so a stamp commit moves HEAD and the next `rederive` re-reads
  sabotage again (143 s). One re-read was paid; after that I stopped re-running rederive (audit's
  digest still reads OK at the new HEAD).

## 3. Decisions, and what decided them

- **Window clamp 1 min–30 d (was 1 h):** the source's observed window is the fact; a 5-item/30 s
  feed forgets in 150 s and a 1 h floor would silently defer past it.
- **Priority backfill in the same refresh, then `min(300, window/2)`:** a cut source whose planned
  check passes its window is re-attempted once; if cut again it waits inside the window, never
  300 s. Unknown history keeps 300 s.
- **`source_state.py` derivation, no new column:** the closed state word + `{kind, code, params}`
  reason are derivable from `next_fetch_at`, the latest run and the pool; a column would be a
  migration and an ADR for facts already present.
- **`accounting` is per run:** ingest strips the persisted `accounting` before calling the plugin;
  without it a run re-reports the previous run's debt.
- **Cursor-only archive paging (no guessed `offset`):** the host refused `offset` at any value
  (2026-11-07); only a cursor the envelope states (`next_cursor`/`cursor`/`next`/`next_offset`) is
  followed; unnamed posts stay `unverified` and counted.
- **Feed paging bounded at 3 pages with a persisted backlog link:** unbounded per-run paging grows
  request count with feed history; the page past the cap is queued in `ctx.state["paging_next"]`
  and stated owed.
- **Splits by responsibility (0 over budget):** completeness arithmetic → `services/completeness.py`;
  ingest result → `services/ingest_result.py`; refresh batches → `services/refresh_batch.py`;
  edition snapshot → `edition_counts.frozen_sources`; pool row/result shapes →
  `repositories/edition_pool.py`; feed next-link → `plugins/feedpages.py`; rss paging →
  `plugins/rss/rss/paging.py`; youtube durations → `plugins/youtube/youtube/durations.py`;
  fullstory accounting/eviction/order → `story_pending`. Three test files split for the same
  reason (rss paging, substack archive, youtube owed).

## 4. Dead ends, with their price

- **`MIN_WINDOW_S` was not applied at first** (~2 min): my first edit to `story_pending.py`
  reverted because a second edit in the same block missed; the test failure (`3600 == 300`) showed
  it immediately and I re-applied.
- **Accounting persisted across runs** (~8 min): the drain DB test reported `skipped_by_budget=6`
  where 0 was expected. Bisected to `_save_plugin_state` storing `accounting`; fixed in ingest
  with a regression assertion in the same DB test.
- **Circular import in `edition_pool`** (~2 min): moving `PoolRead` alone imported `PoolCandidate`
  from `editions` which imported `PoolRead`; moved both shapes.
- **Size gate red by 14 files** (~25 min): budgets are a ratchet (`--write` refuses a raise), so
  each growth had to become a split, not a ceiling bump. `census_classes.py` (167 lines) needed a
  one-line class row + docstring trim; `explain_provenance.py` (ceiling 700) was 701 after the
  merged row and one prose line was merged to fit the formatter.
- **`grab_probe` patched `app.services.refresh.run_ingest/wait_for_sources`** which moved to
  `refresh_batch` in the split (pyrefly missing-attribute caught it); the probe wrapper now patches
  `refresh_batch`.
- **Type-ignore ratchet (380 → 385):** 5 new `# type: ignore` came in with the merged
  refresh-decisions-1 lane (its lane did not run this pin); this lane removed its own three and
  raised the frozen count to 385 with the reason in the worklog and commit.

## 5. What I could not find / where I waited

- Could not run `make grab-probe` against the 16-source dev pool in this lane (no scratch DB
  seeded from the pool here); the scorecard arithmetic is unit-tested and the probe's wiring is
  static-clean + pyrefly-clean. The scratch-DB run is the lander's followup.
- Waited 176 s + 143 s on `rederive`'s wall re-reads (sabotage 127–143 s, parameter-proofs 156 s)
  — paid once at the code commit; the second was the red-stamp-at-other-sha loop described above.

## 6. The one deletion I believe in

`plugins/rss/rss/__init__.py`'s paging loop (93 lines) is gone from the plugin entry module and
lives in `paging.py`; the entry module is back to its 60-line budget. More broadly the duplicated
"accounting dict" assembly in `fullstory.py` now lives in `story_pending.run_accounting`, and the
old `x = {k: v for k, v in ...}`-style copy of `accounting` keys in ingest is replaced by one
`result_record` in `services/completeness.py` (probe) and one `finish_state` in
`services/ingest_result.py`.

## 7. For the next lane (three lines)

- `refresh_defer.deferral_plan` + `story_pending.window_for_moments` own the retention bound; if
  you add a cap, give it a state word from `source_state.STATES` and a `skipped_by_budget` count,
  never a silent log line.
- `make verify-changed` falls back to `verify-fast` on any plugin-path change (`make impact-base`
  shows the rung); lanes run owning tests + static_delta + check_sizes + seam instead.
- `make grab-probe` now prints `offered/stored/invalid/skipped/owed/deferred_s/next_check_at/state`
  per source and `owed= completeness= deferred_sources= cancelled= failed_2x=` on the header; run
  it on the dev pool before trusting the completeness line (unit-tested, not yet dev-pool read).

## 8. Estimates

- Deferral bound + forgetting-feed stub: 35 min (evidenced: one tool session from merge to green).
- Caps/state/accounting + drain DB proof: 40 min (evidenced: test runs in log).
- Backfill (rss paging + substack cursor) + tests: 25 min (evidenced).
- Scorecard + probe wiring: 20 min (evidenced).
- Size splits + static/rederive/walls: 45 min (evidenced; walls alone 176 s + 143 s).
- Remaining risk (unevidenced): a live `make grab-probe` against the dev pool may show a
  `deferred_s`/`owed` shape the probe's pool read counts differently (e.g. a source with no stored
  items yet → `owed` 0 while a deferral is pending); the state word (`deferred`) still names it.


## 10. Tools I did not use, and why

| verb | why |
|---|---|
| `make find TERM=...` | not_needed — the brief and scout study named the owning files directly (refresh_defer, story_pending, fullstory, rss, substack, youtube, grab_probe) |
| `make explain ARGS=...` | not_needed — brief waived the DESIGN exit and named the output shape; no gate needed explaining |
| `make cost CMD='...'` | not_run — the heaviest run was the Postgres slow subset (8 files, 8.3 s) and one `rederive` wall re-read (176 s); no run threatened the machine |
| `make verdict` | not_run — the lane ends with `tip-audit --require-tip` and the owning tests; `make verdict` reads the land-suite receipt the lander owns |
| `make lanes CLAIM=...` | not_used — single-lane worktree, no shared-file question arose |
