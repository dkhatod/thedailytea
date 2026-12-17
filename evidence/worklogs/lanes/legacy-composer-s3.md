# legacy-composer-s3 — work log

**Wall clock:** 2026-12-16T22:20:00-05:00 → 2026-12-16T23:30:00-05:00   **Commands:** ~35   **Guarded seconds:** ~1500
**Tip at start:** `8abaa7ce6` (`origin/land/final5`; S2 stack merged `--no-ff` at `3849e2fb0`, re-derived at `557b2b1c2`)
**Tip at end:** see `STATE.md`   **Files touched:** 142 in the cutover commit + derived pins

## LOG

```jsonl
{"t": "2026-12-16T22:20:00-05:00", "stamp": "observed", "why": "lane start; worktree /tmp/wt-s3 from origin/land/final5"}
{"t": "~22:22", "stamp": "derived", "cmd": "git coworktree add -b lane/legacy-composer-s3 /tmp/wt-s3 origin/land/final5", "exit": 0, "why": "brief-specified worktree"}
{"t": "~22:26", "stamp": "derived", "cmd": "git merge --no-ff lane/legacy-composer-s2-backend-pass2; git merge --no-ff lane/legacy-composer-s2-frontend", "exit": 0, "why": "derived-only conflicts resolved (projection page/tests take the no-numbers shape + final5 head_tree isolation; layout.ts deleted); re-derived at 557b2b1c2"}
{"t": "~22:35", "stamp": "derived", "cmd": "uv run pytest backend/tests/test_migration_legacy_engine_drop.py backend/tests/test_edition_plan_api.py::test_an_edition_an_older_composer_wrote_is_a_plain_404 -q", "exit": 1, "why": "RED first: 4 failed (no 0043, no CURRENT_VERSION, detail/plan answer 200 for old versions)"}
{"t": "~22:55", "stamp": "derived", "cmd": "psql tdt_s3_rehearsal -f /tmp/s3_seed.sql; migrate.py; queries", "exit": 0, "why": "0043 rehearsal: legacy+curated-v1 gone with children, curated/13 byte-identical, item_versions unchanged, columns dropped"}
{"t": "~23:05", "stamp": "derived", "cmd": "TEST_DATABASE_URL=...tdt_s3_test uv run pytest backend/tests/test_migration_legacy_engine_drop.py backend/tests/test_migration_curated_default.py backend/tests/test_migration_curated_page_plans.py backend/tests/test_migration_reader_depth.py backend/tests/test_migration_graph.py backend/tests/test_edition_plan_api.py backend/tests/test_curated_compose_db.py backend/tests/test_edition_preview_curated.py backend/tests/test_edition_preview_writes_nothing.py -q", "exit": 0, "why": "41 passed in 40.36s"}
{"t": "~23:12", "stamp": "derived", "cmd": "uv run python scripts/static_delta.py --base 8abaa7ce6", "exit": 0, "why": "PASS (0 introduced, 0 pre-existing) after type/format fixes and budget re-record"}
{"t": "~23:16", "stamp": "derived", "cmd": "npm run check; npx vitest run state pinnedArticle reader.render server/editions", "exit": 0, "why": "svelte-check 0 errors; vitest 76 passed after updating the legacy hydration guard"}
{"t": "~23:20", "stamp": "derived", "cmd": "uv run python scripts/rederive.py", "exit": 0, "why": "census 94, report green, walls: sabotage 47/47 BITE, proofs 17/17, scenarios 49, parity 76"}
```

## 1. Where I started, and why there

Merged both reviewed S2 branches first (`--no-ff`), because S3 owns the merged tree. The
S2 backend lane had already rehomed every live consumer and removed `app.rankers`; at the
merged tree **no file in `backend/app` imports `app.composition`** — the engine had zero
callers. Then I read the study §4 S3, ADR-0088 am.09, and ran the brief's grep before
believing its column list.

**The brief's owner decision 1 was wrong on three columns, and the grep stopped it.**
`editions.frozen_layout`, `editions.composer_plan` and `editions.composer_version` are not
legacy-only at this tree: `curated_record.py` writes the frozen style and the editorial
plan, `composer_record.py::check_binding` binds the version at every write, and
`api/v1/editions.py`, `repositories/curated_history.py`, `curated/dev/outcomes.py` read
them. Only `editions.composer_reasons`, `editions.layout_schema`, `profiles.composer`
(+ CHECK) and `profiles.layout` (+ generated `layout_schema`) are legacy-only. I dropped
those five columns and **kept the three curated-owned ones**; the ADR amendment records the
correction and the report names it.

## 2. The recon that paid, and the recon that did not

- **Paid:** AST scan of `backend/tests` imports (not text grep): 40 direct importers of
  `app.composition`, then import-graph closure to 3 fixtures + 2 helper-only tests (41 files,
  8,434 LOC). `test_composition_facets.py` / `test_composition_versions.py` look legacy by
  name but import the rehomed `app.core` modules — kept.
- **Paid:** reading `test_migration_curated_default.py` at 0042 before writing 0043: an
  existing migration test that upgrades to `head`, asserts `profiles.composer`, and would
  have broken when head became 0043. Retargeted it to its own revision `000000000042`.
- **Paid:** the FK action query on a scratch DB at 0042: `edition_items` and `edition_cuts`
  are RESTRICT (must delete first), `edition_page_plans`/`item_reads`/`publication_requests`/
  `qualifications` CASCADE, `profile_item_seen`/`item_highlights`/`atlas_snapshots` SET NULL.
- **Did not pay:** scanning the dev `dailytea` DB for schema head — it sits at revision
  0048 from another branch; a fresh scratch DB at 0042 was the only trustworthy schema.
- **Did not pay:** trying `timeout 20 psql` (not installed on macOS), then re-running the
  seed after forgetting `layout_schema` is a generated column; both cost one round trip.

## 3. Decisions, and what decided them

1. **Migration 0043 (`backend/migrations/versions/20261216_1800_0043_legacy_engine_drop.py`)**
   freezes the literal `CURRENT_CURATED_VERSION = "curated/13"` (`curated/` + `SCHEMA_VERSION`
   at this revision); a new test pins it to `composer_record.CURRENT_VERSION` so the DELETE
   cannot drift from the code, and freezing it keeps the historical migration stable if the
   schema bumps again.
2. **DELETE order and scope:** `edition_items`, `edition_cuts` (RESTRICT) for
   `composer_version IS DISTINCT FROM 'curated/13'`, then the editions; CASCADE handles the
   rest. `item_versions` untouched. Predicate is `IS DISTINCT FROM`, so NULL also goes.
3. **Dropped columns:** `profiles.composer` (+ `profiles_composer_known`), `profiles.layout`
   (+ generated `layout_schema`), `editions.composer_reasons`, `editions.layout_schema`.
   Kept: `frozen_layout`, `composer_plan`, `composer_version` (curated-owned; see §1).
4. **Reader 404:** `composer_record.CURRENT_VERSION` + `api/v1/editions.py::_readable` (one
   `SELECT 1 … AND composer_version = :v`) guards detail, plan and cuts; the legacy
   item-select branch and `curated` bool are gone. Frontend: `state.svelte.ts` loses the
   `composerVersion.startsWith('curated/')` gate on body hydration and its legacy comments;
   `server/editions.ts::planUrlFor` always names the plan URL. One plain `not_found` 404.
5. **Doc citations:** 33 whole-path citations in accepted ADRs to the deleted engine are
   licensed in `scripts/doc_path_ledger.json` (pin 54 → 85, with the S3 reason in
   `test_doc_whole_paths.py`); 4 symbol citations in ADR-0053/am.09 were rewritten to
   prose names so `check_doc_citations.py` needed no new HISTORICAL entry.
6. **Type-ignore ratchet:** the deleted legacy tests removed 22 out-of-scope ignores; lowered
   `FROZEN_OUT_OF_SCOPE_TYPE_IGNORES` backend 349 → 327 in the commit that paid it down.
7. **Frontend legacy renderer stays.** `PlacedSheet`/`Sheet.svelte` still backs local
   `SAMPLE_EDITIONS` fixtures, which are not stored editions; owner decision 4 named the
   read attempts, which are removed. Reported, not silently widened.

## 4. Dead ends, with their price

- Re-running `--write` on files whose budget grew because `ruff format` added 1–4 lines
  (two new files, our own budgets): refused by design; removed our new keys and re-recorded.
- `make verify-changed` cannot attribute deleted modules: `--plan` exits naming 39 deleted
  backend files and 10 deleted frontend files ("runs the whole suite instead"). The documented
  fallback; used owning tests + `static_delta` + `check_sizes --changed` and report it.
- `migrate.py --revision` only upgrades; the downgrade rehearsal needs
  `uv run alembic downgrade 000000000042`.
- `test_papers_api.py` grew 4 lines past its recorded 102 budget; moved the column-absence
  assertion into the 0043 test (where it already lives) rather than raise a ceiling.

## 5. What I could not find

- No repo-specific "visibility fixtures" file that reads the real tree: the
  `harness/tests/test_visibility_selector.py` / `test_gate_git.py` composition paths are
  synthetic temp-tree fixtures and need no change. The real fixtures for the deleted page
  contract were the two `page-contract-edition-no1.json` copies (both removed).
- No dev DB at this tree's schema (dev `dailytea` is at 0048 from another branch).

## 6. Where I waited

- `make sabotage` twice (94 s red on a stale STATE.md citation, 96 s green 47/47) and
  `rederive` walls refresh (~195 s): the only long commands; nothing hit the 45-minute cap.
- `TEST_DATABASE_URL=postgresql://dailytea:dailytea@localhost:5432/tdt_s3_test` was pointed
  at a scratch database created and migrated by this lane; `.env` has no `TEST_DATABASE_URL`.

## 7. What I would delete, and what I would keep

- **Believed in:** deleting `backend/app/composition/` (35 `.py`, 4 JSON, 7,609 LOC) and the
  41 legacy test/fixture files (8,434 LOC) — every one had zero live callers, and the 91-file
  cutover commit removes 23,134 lines against 589 added.
- **Kept:** the three curated-owned edition columns; `item_versions`; ADRs; `composition-engine*.md`
  and `curated-edition-*` (rewritten to one engine); the version-binding tests.

## 8. What I would tell the next lane, in three lines

1. Read the owner's column list against `git grep` before dropping it: three of five edition
   columns were the curated edition's own record.
2. An existing migration test that upgrades to `head` will cross your new migration; retarget
   it to its own revision, do not delete its subject.
3. `verify-changed --plan` will always fall back on deleted modules in this repo; own the
   owning tests and the static trio instead.

## 9. Honest numbers

- Cutover commit: 91 files deleted, 23,134 lines removed; 142 files changed, 589 added —
  **evidenced** (`git show --numstat 18c1489d0`).
- Migration rehearsal: before `4|1`, `curated/1|1`, `curated/13|1`, items 3, cuts 1, plans 2,
  item_versions 1; after `curated/13|1`, items 1, cuts 0, plans 1, item_versions 1; hashes
  `c5cd8f8f…` / `f1bb3847…` unchanged — **evidenced** (psql).
- Static delta PASS, check_sizes 0 over budget (3 over ceiling named pre-existing), walls
  sabotage 47/47 BITE, proofs 17/17, scenarios 49, parity 76 — **evidenced**.
- Slow DB tests outside the 41+39 run (full `backend/tests -m slow`), Playwright e2e beyond
  svelte-check/vitest, and `make verify-full` were not run — **evidenced** as not run.

## 10. Tools I did not use, and why

- `make find` — `not_used`: the brief and study named the files; `git grep` answered faster.
- `make explain` — `not_used`: no gate contract changed; explain tables were regenerated by inspection only.
- `make cost` — `not_run`: no command near the memory cap started.
- `make verdict` — `not_run`: base reds were known (flow→styles lint, suite receipt); reported.
- `make lanes` — `not_used`: isolated worktree, no shared checkout edits.
- `make brief-check` — `not_run`: brief + study read whole; no premise table.
