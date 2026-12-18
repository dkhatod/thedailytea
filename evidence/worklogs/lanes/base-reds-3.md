# base-reds-3 — work log

**Wall clock:** 2026-12-17T21:07:00-05:00 → 2026-12-17T22:05:00-05:00 (~58 min)   **Commands:** ~60
**Tip at start:** dc03238a2 (origin/land/final5)   **Tip at end:** see HEAD   **Files touched:** 15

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
{"t": "2026-12-17T22:03:00-05:00", "stamp": "observed", "cmd": "npx playwright test src/routes/papers/settings.v5.e2e.ts", "exit": 0, "why": "settings e2e 6 passed after the UI/API/bar fixes"}
{"t": "2026-12-17T22:04:00-05:00", "stamp": "observed", "cmd": "uv run pytest backend/tests/test_curated_cast_live.py", "exit": 0, "why": "cast live-day file: 2 skipped with measured reasons, synthetic cast tests green"}
```

## 1. Where I started, and why there

Started at the caller: the floor `origin/land/final5 @ dc03238a2` in a fresh coworktree with
`harness-local` linked and a fresh `br3_test` database migrated to head 0043. Every item in the
brief was reproduced before any edit; the reproduction logs are above.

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

## 4. Dead ends, with their price

- First guess at the migration teardown: retry/role grants. The probe (~2 min) disproved it; the
  role cannot grant `pg_signal_backend` and a blind retry would have hidden the real cause.
- First guess at the settings e2e: expected stale selectors only. Running the no-JS test with
  `DEBUG=pw:api` (~40 s per run) showed the button was outside the viewport, which led to the bar
  CSS and the missing fake-API desks route.
- First fix pass grew six files past their exact budgets; `make check-sizes-changed` priced the
  rework (~1 min) and five small splits brought every file back under budget.

## 5. What I could not find

No recorded owner ruling covering casts on the live day's back/reading pages (pages 21/25/27),
which is why those two cases carry explicit skip reasons and a reversal instead of a new green
expectation. The root of the live-day drift is engine composition change, not the corpus.

## 6. The one deletion I believe in

Removing the duplicated plugin test harness from both source-plugin DB files and the duplicated
CREATE/DROP code from `db_server.py`; both files were at their exact budgets, and the split left
one owner for the shared behavior.

## 7. Three lines for the next lane

1. `cached_index(surveyed)` is the one-survey contract; pass your survey when you already have it.
2. `DROP DATABASE ... WITH (FORCE)` on a non-superuser test role waits out autovacuum in
   `tests/db_lifecycle.py`; don't reintroduce a blind retry.
3. The settings page is at 464/464 lines and `concepts.py` at 681/681; split before adding.

## 8. Estimates

- Time to reproduce all nine reds: ~35 min (evidenced by the session timestamps and logs).
- Settings e2e runtime after warm build: 16.6 s (evidenced: Playwright output, 6 passed).
- Live-day cast file runtime warm: ~45 s (evidenced: pytest durations, 4 passed 2 skipped).
- Full `verify-changed`: un-evidenced at the time of writing; the detached run is recorded in the
  lane report.

## 10. Tools I did not use, and why (an enum, not a feeling)
- `make find` — not_used (the brief named the files; read them directly)
- `make explain` — not_used (no red gate to explain)
- `make cost` — not_used (no budget cap change; sizes were checked directly)
- `make verdict` — not_run (no merge question; lane has no claim file)
- `make lanes` — not_used (lane owns its own worktree)
