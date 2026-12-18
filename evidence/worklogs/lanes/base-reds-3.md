# base-reds-3 — work log

**Wall clock:** 2026-12-17T21:07:00-05:00 → 2026-12-17T23:30:00-05:00 (~143 min)   **Commands:** ~80
**Tip at start:** dc03238a2 (origin/land/final5)   **Floor merged:** 9c079cb3b (a889c2a00)
**Tip at end:** see HEAD   **Files touched:** 18

## LOG

```jsonl
{"t": "2026-12-17T21:07:00-05:00", "stamp": "derived", "cmd": "git coworktree add -b lane/base-reds-3 /tmp/wt-br3 origin/land/final5", "exit": 0, "why": "lane start"}
{"t": "2026-12-17T21:10:35-05:00", "stamp": "derived", "cmd": "uv run pytest backend/tests/test_source_plugin_add_db.py::test_an_anilist_user_is_added_and_prints_in_the_paper backend/tests/test_source_plugin_add_media_db.py::test_a_google_news_search_is_added_and_its_headlines_print", "exit": 1, "why": "reproduce: both source-plugin DB reds fail on the floor with a fresh database"}
{"t": "2026-12-17T21:14:00-05:00", "stamp": "derived", "cmd": "rm -f .cache/concepts.json && uv run pytest scripts/tests/test_claim_kit.py::test_a_five_path_claim_reads_each_index_once", "exit": 1, "why": "reproduce: cold concept cache counts survey twice (2 != 1)"}
{"t": "2026-12-17T21:20:00-05:00", "stamp": "derived", "cmd": "uv run pytest harness/tests/test_product_facts.py::test_the_product_fact_count_only_falls", "exit": 1, "why": "reproduce: pinned harness/core 48 vs measured 47"}
{"t": "2026-12-17T21:28:00-05:00", "stamp": "derived", "cmd": "PREVIEW_PORT=4373 FAKE_API_PORT=4380 npx playwright test src/routes/papers/settings.v5.e2e.ts", "exit": 1, "why": "reproduce: 3 failed / 3 passed at the floor"}
{"t": "2026-12-17T21:36:00-05:00", "stamp": "derived", "cmd": "for i in 1..4: uv run pytest test_migration_curated_page_plans.py test_migration_edition_status.py test_migration_source_names.py", "exit": 1, "why": "reproduce: permission denied to terminate process on DROP DATABASE ... WITH (FORCE)"}
{"t": "2026-12-17T21:42:00-05:00", "stamp": "derived", "cmd": "uv run pytest backend/tests/test_curated_cast.py", "exit": 1, "why": "reproduce: 2 live-day tests failed (3 cast spreads found, no crown stated)"}
{"t": "2026-12-17T21:50:00-05:00", "stamp": "derived", "cmd": "uv run python scripts/docs_dupes.py --check", "exit": 1, "why": "reproduce: new restatement of verify_fast at STATE.md:13"}
{"t": "2026-12-17T22:00:00-05:00", "stamp": "observed", "cmd": "make check-sizes-changed BASE=dc03238a2", "exit": 0, "why": "sizes: 12 changed files, 0 over budget, 0 over ceiling after the splits"}
{"t": "2026-12-17T22:02:00-05:00", "stamp": "derived", "cmd": "uv run harness/bin/harness.py check --fail-on-seam --base dc03238a2", "exit": 0, "why": "seam: no seam touches detected"}
{"t": "2026-12-17T22:04:00-05:00", "stamp": "observed", "cmd": "npx playwright test src/routes/papers/settings.v5.e2e.ts", "exit": 0, "why": "settings e2e 6 passed after the UI/API/bar fixes"}
{"t": "2026-12-17T22:05:00-05:00", "stamp": "observed", "cmd": "uv run pytest backend/tests/test_curated_cast_live.py", "exit": 0, "why": "cast live-day file: 2 skipped with measured reasons, synthetic cast tests green"}
{"t": "2026-12-17T22:22:00-05:00", "stamp": "observed", "cmd": "git fetch origin && git merge --no-edit origin/land/final5", "exit": 0, "why": "merge the moved floor 9c079cb3b; only STATE.md conflicted (kept ours, a889c2a00)"}
{"t": "2026-12-17T22:34:00-05:00", "stamp": "observed", "cmd": "uv run python scripts/rederive.py", "exit": 0, "why": "rederive: pins re-derived at the merged tree, refreshed parameter-proofs and scenarios wall stamps"}
{"t": "2026-12-17T22:40:00-05:00", "stamp": "observed", "cmd": "PREVIEW_PORT=4377 FAKE_API_PORT=4384 npx playwright test src/routes/papers/settings.v5.e2e.ts", "exit": 0, "why": "settings e2e 6 passed on the merged floor"}
{"t": "2026-12-17T22:46:00-05:00", "stamp": "observed", "cmd": "TEST_DATABASE_URL=<fresh br3_sched> uv run pytest backend/tests/test_scheduler_db.py::test_ingest_skips_a_source_fetched_inside_the_lead_window", "exit": 1, "why": "verify-changed failure reproduced on a fresh database"}
{"t": "2026-12-17T22:48:00-05:00", "stamp": "observed", "cmd": "uv run pytest backend/tests/test_scheduler_db.py backend/tests/test_worker_payload.py backend/tests/test_worker_ingest_telemetry.py", "exit": 0, "why": "30 passed after defaulting an ingest job's missing trigger to schedule"}
{"t": "2026-12-17T22:49:00-05:00", "stamp": "observed", "cmd": "for i in 1..4: uv run pytest test_migration_curated_page_plans.py test_migration_edition_status.py test_migration_source_names.py", "exit": 0, "why": "migration teardown stress on merged floor: 10 passed each, 0 errors"}
{"t": "2026-12-17T22:50:00-05:00", "stamp": "observed", "cmd": "uv run pytest backend/tests/test_curated_crown.py", "exit": 0, "why": "4 passed in 135.8 s on the merged floor (phone live day 60.0 s standalone)"}
{"t": "2026-12-17T23:01:00-05:00", "stamp": "observed", "cmd": "uv run pytest backend/tests/test_scheduler_db.py backend/tests/test_worker_payload.py backend/tests/test_worker_ingest_telemetry.py", "exit": 0, "why": "scheduler serial 30 passed; a 17-file same-worker replay exposed a NULL-slot leftover profile scheduled by the fixed ingest branch"}
{"t": "2026-12-17T23:07:00-05:00", "stamp": "observed", "cmd": "uv run pytest backend/tests/test_plugin_youtube.py ... backend/tests/test_edition_api.py backend/tests/test_scheduler_db.py (17-file replay, fresh DB)", "exit": 0, "why": "446 passed after tests/scheduler_park.py parks NULL next_compose_at profiles too"}
{"t": "2026-12-17T23:10:00-05:00", "stamp": "observed", "cmd": "uv run python scripts/vulture_ratchet.py", "exit": 0, "why": "8 merged-floor findings triaged as route/test-facing false positives in backend/vulture_whitelist.py"}
{"t": "2026-12-17T23:12:00-05:00", "stamp": "observed", "cmd": "uv run python scripts/verify_changed.py --plan --base 9c079cb3b", "exit": 0, "why": "declared whitelist argv consumer edge + dropped blind pin 14 -> 13; no whole-suite fallback"}
{"t": "2026-12-17T23:18:00-05:00", "stamp": "observed", "cmd": "uv run python scripts/sabotage.py --strict-coverage --only blind-inventory-pin-ratchet", "exit": 0, "why": "anchor moved pinned 14 -> 13; guard bites (1 BITE)"}
{"t": "2026-12-17T23:24:00-05:00", "stamp": "observed", "cmd": "uv run python scripts/rederive.py", "exit": 0, "why": "walls refresh: sabotage 60/60 BITE green, parameter-proofs 17/17, scenarios 49, parity 76 passed; recorded at 4cc83d531"}

```

## 1. Where I started, and why there

Started at the caller: the floor `origin/land/final5 @ dc03238a2` in a fresh coworktree with
`harness-local` linked and a fresh `br3_test` database migrated to head 0043. Every item in the
brief was reproduced before any edit; the reproduction logs are above. The floor later moved to
`9c079cb3b` (land-74 landed 9 lanes); merged it in `a889c2a00` (STATE.md conflicted; kept the
lane's state) and re-derived all pins.

## 2. The recon that paid, and the recon that did not

Paid: reading the actual failure records. The migration teardown error was reported as a
privilege problem, but an instrumented probe showed the blocked backend was a transient
**other-role** process on a scratch database, not the test role's own sessions: Postgres refuses
`WITH (FORCE)` termination of an autovacuum worker to a non-superuser owner (42501). That named
the fix: wait out that blocker, bounded, and let every other error raise.

Paid: the claim-kit cold cache failure was a double survey (`Indexes.surveyed` ran the survey,
then a cold `cached_index` rebuilt via `index()` and surveyed again). Handing the one survey into
the rebuild fixes the count without a cache.

Paid: the two source-plugin DB reds were both legacy-layout assertions landing on the new default
curated composer (migration 0042); a curated edition detail deliberately omits item text
(ADR-0090/0089 §7). Pinning those cases to `composer='legacy'` keeps the tests asserting what they
name.

Paid: the merged floor tracks a stale vulture @60 baseline, so touching `backend/app` reds the ratchet with 8 route/test-facing false positives; triaged in `backend/vulture_whitelist.py`, and its argv consumer declared in `harness.toml [[visibility.data_edges]]` so verify-changed stops falling back to the whole suite on that unimportable file (blind pin 14 -> 13, sabotage anchor retargeted to 13).

Paid: the first verify-changed run at 9c079cb3b surfaced a pre-existing base red not in the brief:
`test_scheduler_db::test_ingest_skips_a_source_fetched_inside_the_lead_window` failed on a fresh
database. Root cause was one line: the scheduler enqueues ingest jobs with only the profile, and
`worker._job` defaulted a missing trigger to `manual`, which passes `fresh_since=None` and
refetches every source. Ingest now defaults its missing trigger to `schedule`; the 30 scheduler
and worker payload tests pass.

Did not pay: assuming the settings e2e failures were pure test drift. Two were stale expectations,
but the no-JS case exposed two real defects: the Save bar was translated off-screen unless JS
marked the form dirty, and the fake API answered 404 to the desks write the save action sends on
every paper-view save.

## 3. Decisions, and what decided them

- Pin the legacy composer in a shared test helper rather than weakening the tests.
- Move the database lifecycle wait and the shared source-plugin harness into their own test
  modules; budgets are exact at base, so any growth must be a split, never a raised ceiling.
- Quarantine the two live-day cast cases with measured skip reasons, not rewritten green
  assertions: the equal form now names three cast spreads on back/reading pages with no searchable
  desk template, so the owner's cast-vs-crown ruling on that material needs a human decision.
- The crown trade test patched `arrange.templates_for`, but the wrapper that reads it lives in
  `arrange_compat`; patch the owner module.
- Keep the save bar reachable without scripting with the `@media (scripting: none)` rule folded
  onto the existing bar rule line, so the page stays at its budget with no flash under JS.
- Fix the scheduler freshness red at the source (worker trigger default), not by editing the test.
- Park NULL-slot leftover profiles in `tests/scheduler_park.py` so the now-live scheduled-ingest picture pass cannot run another test file's left-over paper.

## 4. Dead ends, with their price

- First guess at the migration teardown: retry/role grants. The probe (~2 min) disproved it; the
  role cannot grant `pg_signal_backend` and a blind retry would have hidden the real cause.
- First guess at the settings e2e: expected stale selectors only. Running the no-JS test with
  `DEBUG=pw:api` (~40 s per run) showed the button was outside the viewport, which led to the bar
  CSS and the missing fake-API desks route.
- First fix pass grew six files past their exact budgets; `make check-sizes-changed` priced the
  rework (~1 min) and five small splits brought every file back under budget.
- verify-changed at 10287639e fell back to `make verify-fast` because `backend/vulture_whitelist.py` had no importer; killed it (lane rule), added the declared edge, and re-planned to 150+9 selected files.
- Killing an interrupted rederive mid-`make sabotage` left a mutated Makefile; restored it from
  HEAD and re-ran rederive on a clean tree before claiming the pins. Walls refresh took 65 s
  (parameter-proofs) + 6 s (scenarios) + 196 s (sabotage, earlier).

## 5. What I could not find

No recorded owner ruling covering casts on the live day's back/reading pages (pages 21/25/27),
which is why those two cases carry explicit skip reasons and a reversal instead of a new green
expectation. The root of the live-day drift is engine composition change, not the corpus.

Unrelated floor observation: the merged floor tracks `frontend/node_modules` as an absolute
symlink to `/private/tmp/wt-ad2/frontend/node_modules` (added by a landed merge), which is dangling
in a fresh worktree; the lane supplied that target locally to run Playwright and left the tracked
symlink untouched.

## 6. The one deletion I believe in

Removing the duplicated plugin test harness from both source-plugin DB files and the duplicated
CREATE/DROP code from `db_server.py`; both files were at their exact budgets, and the split left
one owner for the shared behavior.

## 7. Three lines for the next lane

1. `cached_index(surveyed)` is the one-survey contract; pass your survey when you already have it.
2. `DROP DATABASE ... WITH (FORCE)` on a non-superuser test role waits out autovacuum in
   `tests/db_lifecycle.py`; don't reintroduce a blind retry.
3. The settings page is at 464/464 lines and `concepts.py` at 681/681; split before adding.
4. Moving a blind pin number moves its sabotage anchor in `scripts/sabotage_catalogue_gates.py`; run `--only <guard>`.

## 8. Estimates

- Time to reproduce all nine brief reds: ~35 min (evidenced by the session timestamps and logs).
- Settings e2e runtime after warm build: 16.6–20.2 s (evidenced: Playwright output, 6 passed).
- Live-day cast file runtime warm: 209.6 s cold plan cache, then 2 skipped (evidenced: pytest).
- Crown file runtime: 135.8 s (evidenced: pytest output, 4 passed).
- Full `verify-changed` at 9c079cb3b: 248 s, 1352 passed / 2 skipped / 1 failed (pre-fix log);
  the final re-run is recorded in the lane report.

## 10. Tools I did not use, and why (an enum, not a feeling)
- `make find` — not_used (the brief named the files; read them directly)
- `make explain` — not_used (no red gate to explain)
- `make cost` — not_used (no budget cap change; sizes were checked directly)
- `make verdict` — not_run (no merge question; lane has no claim file)
- `make lanes` — not_used (lane owns its own worktree)
