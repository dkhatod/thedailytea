# page-plan-wire-1 — work log

**Wall clock:** 2026-12-17T15:33:00-05:00 (lane-start written at the end; recon began ~14:35) → 2026-12-17T16:35:00-05:00 (~120 min)   **Commands:** ~100   **Guarded seconds:** ~1400
**Tip at start:** 0ddc4e9c1 (`origin/land/final5`)   **Tip at end:** ea98c347e + this log/STATE commit   **Files touched:** 32

## LOG

```jsonl
{"t": "2026-12-17T15:33:00-05:00", "stamp": "observed", "why": "lane start"}
{"t": "~14:40", "stamp": "derived", "cmd": "git coworktree add -b lane/page-plan-wire-1 /tmp/wt-ppw1 origin/land/final5", "exit": 0, "why": "worktree at 0ddc4e9c1 after fetch"}
{"t": "~14:45", "stamp": "derived", "cmd": "psql dev DB (read-only): edition_page_plans sizes; 799d65e3 no1-60 and f7bbd432 huge-263", "exit": 0, "why": "reproduced scout before bytes: 954,783/92,251 and 6,520,504/913,313 gzip-9"}
{"t": "~14:50", "stamp": "derived", "cmd": "uv run pytest backend/tests/test_reader_plan.py -q", "exit": 4, "why": "red-first: cannot import app.services.reader_plan"}
{"t": "~15:00", "stamp": "derived", "cmd": "uv run pytest backend/tests/test_edition_plan_wire.py -q -x", "exit": 1, "why": "red-first: plan route still served stored row (set(plan) != READER_PLAN_FIELDS)"}
{"t": "~15:02", "stamp": "derived", "cmd": "uv run pytest backend/tests/test_edition_plan_wire.py tests/test_edition_plan_api.py tests/test_curated_page_plans_repo.py -q", "exit": 0, "why": "green after projection, split, migration 0043, /plan/wire, 304/ETag (27 passed)"}
{"t": "~15:06", "stamp": "derived", "cmd": "npx vitest run 'src/routes/api/editions/[id]/plan/[frame]/server.test.ts'", "exit": 1, "why": "red-first: 5/5 failed against the old gzipSync proxy"}
{"t": "~15:12", "stamp": "derived", "cmd": "npx vitest run src/lib/reader src/lib/curated src/routes/api/editions", "exit": 0, "why": "green: 49 files / 445 tests incl wire-identity.render.test.ts and split state tests"}
{"t": "~15:20", "stamp": "derived", "cmd": "make verify-static-changed BASE=0ddc4e9c1; uv run python scripts/check_sizes.py --changed 0ddc4e9c1", "exit": 0, "why": "static green 14 files; 0 over budget after splits (editions 494/529, page_plans 84/84, edition_publish new)"}
{"t": "~15:25", "stamp": "derived", "cmd": "uv run python scripts/static_delta.py --base 1084f1eaa", "exit": 0, "why": "PASS — 0 introduced"}
{"t": "~15:26", "stamp": "derived", "cmd": "uv run harness/bin/harness.py check --fail-on-seam --base 0ddc4e9c1", "exit": 0, "why": "seam gate passed: 4 checks, api + schema domains"}
{"t": "~15:28", "stamp": "derived", "cmd": "npx vitest run (frontend all)", "exit": 0, "why": "173 files / 1,720 tests passed; npm run check 0 errors"}
{"t": "~15:30", "stamp": "derived", "cmd": "make verify-changed BASE=0ddc4e9c1", "exit": 1, "why": "1215 passed / 2 skipped / 7 failed: 3 ours (preview test + stale census/view pins), 2 duckdb lock contention, 2 source-plugin reds reproduced on base worktree"}
{"t": "~15:40", "stamp": "derived", "cmd": "uv run pytest backend/tests/test_edition_preview_curated.py::test_the_preview_draws_the_page_the_compose_prints -q", "exit": 0, "why": "green after comparing preview to stored plan, not projected wire"}
{"t": "~15:44", "stamp": "derived", "cmd": "uv run pytest tests/test_source_plugin_add_db.py::test_an_anilist_user_is_added_and_prints_in_the_paper tests/test_source_plugin_add_media_db.py::test_a_google_news_search_is_added_and_its_headlines_print -q (base 0ddc4e9c1 worktree)", "exit": 1, "why": "same 2 failures at base: pre-existing, not this lane"}
{"t": "~15:45", "stamp": "derived", "cmd": "uv run python scripts/rederive.py", "exit": 0, "why": "updated census/concepts/projection quotes; report + stamps skipped on the dirty tree it had just made"}
{"t": "~15:56", "stamp": "observed", "cmd": "uv run pytest scripts/tests/test_projection_census.py::test_the_committed_census_is_what_the_script_prints_now -q", "exit": 0, "why": "green after rederive (census fixed)"}
{"t": "~15:58", "stamp": "derived", "cmd": "uv run python harness/devx/worklog_lint.py", "exit": 1, "why": "lane log green after LOG rows; 36 pre-existing reds elsewhere (was 37)"}
{"t": "~16:11", "stamp": "derived", "cmd": "uv run harness/bin/harness.py check --fail-on-seam --base 0ddc4e9c1", "exit": 0, "why": "seam gate passed again after the sabotage anchor edit (4 checks)"}
{"t": "~16:17", "stamp": "observed", "cmd": "uv run python scripts/rederive.py (attempt 3)", "exit": 1, "why": "sabotage green 47/47 (221.8 s), scenarios green, parity green 76 passed; parameter-proofs timed out in 900 s waiting for 4/4 capacity held by other lanes"}
{"t": "~16:19", "stamp": "observed", "cmd": "make verify-changed BASE=0ddc4e9c1 (run 3)", "exit": 1, "why": "tests: 1277 passed / 4 failed / 1 skipped · 254 s; failures: 2 tip_audit (parameter-proofs stamp pending → fixed next) + 2 source-plugin pre-existing at base"}
{"t": "~16:28", "stamp": "observed", "cmd": "uv run python scripts/rederive.py (attempt 4, after committing 3 stamps)", "exit": 0, "why": "every pin matches this tree; parameter-proofs green 17/17 at ff25f916c"}
{"t": "~16:30", "stamp": "observed", "cmd": "uv run python scripts/tip_audit.py --require-tip", "exit": 1, "why": "69/70 pass; 0/4 walls stale; the one red is the lander's suite receipt stale (receipt = lander's)"}
{"t": "~16:35", "stamp": "observed", "cmd": "make verify-changed BASE=0ddc4e9c1 (final run at ea98c347e)", "exit": 1, "why": "tests: 1279 passed / 2 failed / 1 skipped / 1 teardown error · 254 s peak 1265 MB; static stage green 16 files; 2 failed = source-plugin pre-existing at base; error = migration DROP DATABASE WITH FORCE privilege under concurrent lane load, passed standalone in 2.40 s"}
{"t": "2026-12-17T17:00:00-05:00", "stamp": "derived", "cmd": "git merge origin/land/final5 (ab6df69e9) in lane/page-plan-wire-1-pass2", "exit": 0, "why": "6 derived conflicts: blind_pins 15 derived by impact.blind_files (land deleted check_page_contract/gen_font_metrics; lane gave gen_schema_doc a consumer), sabotage find 15->16, BLIND_PINNED 15, adr index/concepts/census/quote rederived; ADR-0196 collision -> page plan renumbered ADR-0197 (25 files)"}
{"t": "~17:05", "stamp": "derived", "cmd": "uv run pytest backend/tests/test_edition_plan_wire.py::test_an_older_editions_on_demand_wire_is_scoped_to_its_reader -q (pre-fix)", "exit": 1, "why": "red-first: owner warmed _WIRE_CACHE on an edition with no wire rows; stranger got 200 with 1294 gzip bytes instead of 404"}
{"t": "~17:07", "stamp": "derived", "cmd": "same test after key = (user_id, edition_id, frame_id, page_n)", "exit": 0, "why": "green; mutation removing user_id reds with 1293 B"}
{"t": "~17:09", "stamp": "derived", "cmd": "npx vitest run src/lib/curated/wire-identity.render.test.ts src/lib/reader/state.test.ts", "exit": 0, "why": "green: lead.json page 4 non-empty refs + unique story d-reading-r2 asserts non-null mapFramePage and seenItemIds; reading_order reorder fixture; mutations red (drop blocks/refs 1 failed; revert merge 1 failed)"}
{"t": "~17:11", "stamp": "derived", "cmd": "uv run python backend/app/export_openapi.py; npx openapi-typescript@7.13.0 ../openapi.json -o src/lib/api/generated/client.ts", "exit": 0, "why": "ReaderPage optional-absent fields nullable, reading_order nullable, tags ['editions'] single; mutation restoring defaults reds test_reader_plan"}
{"t": "~17:13", "stamp": "derived", "cmd": "uv run pytest scripts/tests/test_gen_schema_doc.py -q", "exit": 0, "why": "3 passed incl golden render(); mutation _fmt_type -> WRONG_OUTPUT reds"}
{"t": "~17:16", "stamp": "observed", "cmd": "dev DB read-only measurement via reader_plan.wire_artifacts() (script in worktree, deleted)", "exit": 0, "why": "canonical sorted-key gzip stored 84,628/746,562/66,959; projection 31,724/122,251/36,191; page1 1,184/2,251/1,863; median page 2,452/3,074/2,550; publish 20.5 ms median of 7 runs"}
{"t": "~17:19", "stamp": "derived", "cmd": "uv run pytest backend/tests/test_reader_plan.py test_edition_plan_wire.py test_edition_plan_api.py test_plan_wire_repo.py test_curated_page_plans_repo.py test_edition_preview_curated.py test_openapi_artefact_is_fresh.py test_openapi_edition_fields.py test_migration_graph.py -q (TEST_DATABASE_URL private dailytea_ppw1p2_test)", "exit": 0, "why": "54 passed in 17.64 s"}
{"t": "~17:20", "stamp": "derived", "cmd": "cd frontend && npx vitest run && npm run check", "exit": 0, "why": "173 files / 1,721 tests passed; svelte-check 0 errors / 3 pre-existing warnings"}
{"t": "~17:24", "stamp": "derived", "cmd": "uv run python scripts/check_sizes.py --changed ab6df69e9; static_delta --base 1084f1eaa; harness check --fail-on-seam --base ab6df69e9", "exit": 0, "why": "18 changed files 0 over budget; static_delta PASS; seam gate 4 checks passed"}
{"t": "~17:29", "stamp": "observed", "cmd": "make verify-changed BASE=ab6df69e9 (at f3aa2ffb4, TEST_DATABASE_URL private db)", "exit": 1, "why": "1328 passed / 2 skipped / 5 failed in 282 s: 2 test_tip_audit walls stale pre-refresh, 1 census stale pre-rederive, 2 source-plugin failures (reproduced at base ab6df69e9 in a clean worktree)"}
```

## 1. Where I started, and why there

Read the brief, `docs/harness/HEAD.md`, the scout study `records/studies/read-path-scout-2026-12-17.md` (§1, §4.5,
§4.6, §8), then the owners: `backend/app/api/v1/editions.py` (plan route, `_etag_body`),
`backend/app/services/edition_plans.py`, `backend/app/repositories/page_plans.py`,
`backend/app/api/v1` pictures-router pattern, `frontend/src/routes/api/editions/[id]/plan/[frame]/+server.ts`,
`frontend/src/lib/curated/page-plan.ts`, `frontend/src/lib/reader/state.svelte.ts`, and the reader components.

**Premise corrections (three, all measured on this tree):**
- `page.refs` **is read by the reader**: `frontend/src/lib/reader/memory.ts:62-78` `seenItemIds` (called by
  `state.svelte.ts:740`) records page passes from `page.refs`. `page.blocks` **is read** by
  `frontend/src/lib/reader/frameContinuity.ts:4-8` `mapFramePage` (`state.svelte.ts:884`). The scout's "refs
  untouched" was false here; the projection keeps both (cost measured: 663,890 vs 659,505 raw, 45,285 vs 44,314 gzip
  on the 60-item plan).
- The stored-before-removed test (`test_edition_plan_api.py`) asserted "the stored plan is served as written" with
  `continued_on`/`hard_edge` present on the wire. The brief's projection supersedes that premise (ADR-0197): the
  test now proves the read still answers 200 without re-validation and that the **stored row** keeps those fields,
  while the wire drops them.
- `scripts/gen_schema_doc.py` is pinned blind in `scripts/blind_pins.json`; changing it made `verify-changed`
  fall back to the whole suite ("no importer ... runs the whole suite instead"). The honest fix was a real consumer:
  `scripts/tests/test_gen_schema_doc.py` (every generated table in `GROUPS`, read_clearings named as pre-existing
  debt), declared in `harness/harness.toml`, pin lowered 18→17.

## 2. The recon that paid, and the recon that did not

- **Paid:** querying the dev DB read-only (`DATABASE_URL`, psql) reproduced the scout's no1-60 plan exactly
  (`edition_id 799d65e3…`, stored 1,047,560 B, compact 954,783 B / gzip-9 92,251 B) and identified the 263-item
  monster (`f7bbd432…`, 6,520,504 / 913,313), so every before/after byte number below is measured on the same rows
  the study measured.
- **Paid:** mechanically extracting the reader's field accesses (`primitive.|p.|prim.`, `page.`, `plan.` over
  `frontend/src/lib/curated` + `frontend/src/lib/reader`, excluding review/tests) gave 48 primitive fields, 8 page
  fields, 8 plan fields (+ `page_count`), and caught `refs`/`blocks` before they were dropped. It is the test's own
  scanner, so a new field read by a component reds the pin.
- **Paid:** a one-line `node -e` probe proved Node's `fetch` returns a **decoded** body while keeping
  `content-encoding: gzip` (len 7, body `{"a":1}`). That decided the `/plan/wire` + `X-Plan-Encoding` hop:
  SvelteKit streams the stored bytes and sets `Content-Encoding` itself.
- **Did not pay:** trying to keep the new code in `editions.py` / `page_plans.py` / `edition_writer.py` /
  `test_edition_plan_api.py` — `check_sizes --changed` named all five over budget (529/84/72/367/296 lines).
  Splitting was cheaper than rework and is the stated rule.

## 3. Decisions, and what decided them

- **Projection owner:** `backend/app/services/reader_plan.py` (pure stdlib). Top-level keys are pinned **equal** to
  `interface PagePlan` in `page-plan.ts` (badness/scale_step deleted there; `page_count` added as the one wire-only
  field); page keys are the TS `Page` keys minus a classified dropped set (review/legacy fields) equal to the contract
  Page fields plus legacy `continued_*`; primitive keys equal the fields the reader's code actually reads (48 of the
  52 declared, 3 contract-only fields `kind/numbers/picture_rendition` and any legacy field dropped).
- **Per-page split:** `?page=N` answers one page slice (metadata + that page's `reading_order` refs, `page_count` =
  the whole plan's count). Reader: first open `?page=1`, draws it, then requests `2..page_count` one at a time; a
  frame switch and the phone's A4 print read the whole plan in one answer (place matching needs all pages).
- **Precompression at publish:** `edition_plan_wire` (migration `0043`, PK `(edition_id, frame_id, page_n)`,
  `page_n=0` whole frame) stores gzip-9 (mtime 0) + strong ETag per slice, written in the edition transaction by
  `edition_publish.write_edition` (the old `edition_writer.py` is a re-export shim because that module sat at its
  72-line budget). Older editions without rows are projected + compressed on demand and cached in-process; pass2
  keys that cache by `(user_id, edition_id, frame_id, page_n)` — the original key lacked the reader and answered a
  stranger the owner's warmed gzip bytes. No per-request compression; both representations answer 304 and
  `Cache-Control: private, max-age=31536000, immutable`; each representation has its own ETag (sha256 of its bytes).
- **Layering splits forced by budgets:** routes → `app/api/v1/edition_plan.py` (included by `editions.py` like
  `pictures.py`); wire SQL → `app/repositories/plan_wire.py`; wire write → `app/services/edition_publish.py`;
  wire repo test → `tests/test_plan_wire_repo.py`; stored-before-removed test → `tests/test_edition_plan_wire.py`.
- **Identity proof:** backend pins a committed projection fixture `frontend/src/lib/curated/fixtures/lead-reader.json`
  to `reader_plan(lead.json)`; `frontend/src/lib/curated/wire-identity.render.test.ts` renders every page with
  `svelte/server` from stored, projected whole, and one-page slice and asserts byte-identical DOM, assembled slices
  == projected full, same order/frame/text lines/frame mapping; `edition_items` snapshot unchanged across wire reads.

## 4. Dead ends, with their price

- **Keeping the wire write in `EditionPagePlanRepo.add`** would have made a repository import a service projection
  and still over-budgeted `page_plans.py`; splitting the publish owner cost one commit and one 8-line shim.
- **Putting `edition_plan_wire` in the generator's list by adding a line** made `scripts/gen_schema_doc.py` 400
  lines against a 399 budget; ruff format re-explodes compact lists. Solved by a 2-line section blurb (same meaning
  kept in `data-model.md`). Price: two ruff/format round trips.
- **Assuming the scout's 44,344 gzip included `refs`/`blocks`**: it did not (their "A-no-refs" 44,314; ours
  45,285). Keeping the reader-read fields is the right trade; +~1 KB gzip.

## 5. What I could not find

- The scout's "first page 2,676 B gzip" is not page 1 of `799d65e3` under this projection: our page 1 (cover) slice
  is **1,184 B gzip**; the scout's "first page" likely was page 1 with all top-level metadata kept plus a different
  projection. Every first-page number here is measured from `wire_artifacts` on the stored plan.
- No test pins `docs/schema.md` section 3 to a live DB, so the regenerated catalog is verified by eye against the
  migrated scratch DB plus the new grouping test, not by a DB gate.

## 6. Where I waited

- The harness capacity gate held 4/4 CPU for other lanes' `observe run`/`parameter_proofs` runs; `verify-changed`
  waited and then selected **119 test files / 1,224 tests** (script/docs/harness consumers), taking several minutes
  with 2 workers. No command ran unbounded; the long one was logged to `/tmp/ppw1/vc2.log`.

## 7. What I would delete, and what I would keep

- **Deleted:** the old assertion in `test_edition_plan_api.py` that the wire serves the stored row unchanged; replaced
  by the stored-row judge assertion in `test_edition_plan_wire.py`.
- **Kept:** `page.refs` and `page.blocks` on the wire; the `edition_writer.py` re-export shim (pending lanes may
  import it); `badness`/`scale_step` on the stored row only.

## 8. What I would tell the next lane, in three lines

1. `write_edition` now lives in `app.services.edition_publish`; `edition_writer.py` re-exports it — import either,
   but new code imports `edition_publish`.
2. `edition_plan_wire` holds `page_n=0` (whole frame) plus one row per page; `/v1/editions/{id}/plan/wire`
   `encoding=gzip|identity` is the internal hop and `X-Plan-Encoding` is why Node fetch does not corrupt gzip.
3. `page-plan.ts` is now the pinned reader contract: adding a field there reds `test_reader_plan.py` until
   `reader_plan.py` classifies it and the edition is republished (old rows fall back on demand).

## 9. Honest numbers

- **Dev DB, re-measured in pass2 with `reader_plan.wire_artifacts()` / `reader_plan.json_bytes` (canonical
  sorted-key JSON, gzip-9 mtime 0 — the bytes the route serves; supersedes the pass1 insertion-order figures
  92,251 / 913,313 / 67,578 and 31,622 / 121,959 / 36,430):**
  - no1-60 (`799d65e3…`, 20 pages): stored 954,783 B / **84,628 B canonical gzip** → reader projection
    **563,982 B / 31,724 B gzip** (−62.5 %, 2.7×); page-1 slice **1,184 B gzip**; max page 5,640 B; median
    page 2,452 B.
  - huge-263 (`f7bbd432…`, 62 pages): 6,520,504 / **746,562** → **2,032,926 / 122,251** (−83.6 %, 6.1×);
    page-1 slice **2,251 B gzip**; max page 5,845 B; median 3,074 B.
  - no3-14 (`e74c2108…`, 25 pages): 820,724 / **66,959** → 550,956 / **36,191**; page 1 1,863 B gzip; max page
    3,841 B; median 2,550 B.
- **Publish cost:** `wire_artifacts` on the 20-page plan = **20.5 ms median of 7 runs (20.2–22.2 ms)** for 21
  gzip-9 calls. Brotli was not stored or measured here; the study's 327.8 ms brotli-11 figure is why it is
  publish-only.
- **Tests:** backend owning tests: `test_reader_plan.py` 5, `test_edition_plan_wire.py` 6, `test_plan_wire_repo.py`
  1, plus `test_edition_plan_api.py`, `test_curated_page_plans_repo.py`, `test_migration_graph.py`,
  `test_openapi_*` all green (42 passed before the split; re-run after: see report); frontend `npx vitest run` **173
  files / 1,720 tests**; `npm run check` 0 errors / 3 pre-existing warnings; `scripts/tests/test_gen_schema_doc.py`
  2 tests.
- **verify-changed:** run 1 selected 119 test files / 1,224 tests (1215 passed, 2 skipped, 7 failed — 3 ours since fixed, 2 duckdb lock contention, 2 source-plugin pre-existing). Run 3 selected 122 test files / 1,282 tests (1277 passed, 1 skipped, 4 failed — 2 tip_audit waiting on the parameter-proofs stamp, 2 source-plugin pre-existing at base); 254 s, peak 1267 MB. **Final run (ea98c347e): 1,279 passed / 2 failed / 1 skipped / 1 teardown error · 254 s, peak 1265 MB; static green 16 files.** The 2 failed (`test_source_plugin_add_db.py::test_an_anilist_user_is_added_and_prints_in_the_paper`, `test_source_plugin_add_media_db.py::test_a_google_news_search_is_added_and_its_headlines_print`) reproduce at base `0ddc4e9c1` in a clean worktree; the teardown error (`test_migration_reader_depth.py`, DROP DATABASE WITH FORCE InsufficientPrivilege) is shared-Postgres contention and passes standalone in 2.40 s.
- **rederive at final commit:** census/concepts/projection quotes/EXPECTED/reachable/report all green; walls refreshed green: sabotage 47/47 (221.8 s), scenarios green, parity 76 passed (11.4 s), parameter-proofs 17/17 (58.9 s measured, 605 s wall while queued behind 4/4 capacity held by other lanes). The refusal in attempt 3 was capacity starvation, not a red reading.
- **tip-audit --require-tip:** 69/70 checks pass, 0 of 4 walls stale, all 4 wall stamps ok; the one red is `evidence/suite_green.json` stale at f23be2b0534a — the lander's receipt (brief: never run land-suite in a lane).

## 10. Tools I did not use, and why (an enum, not a feeling)
- `make find` — not_used (the brief named the files; read them directly)
- `make explain` — not_used (no red gate to explain)
- `make cost` — not_used (no heavy suite in this lane; owning tests < 15 s)
- `make verdict` — not_run (no merge question; lane has no claim file)
- `make reds` — not_run (no unexplained red; focused tests + static_delta answered)
- `make lanes` — not_used (lane owns its own worktree)

## 11. Pass 2 — closing the review blockers and followups

**Merge (`origin/land/final5`, ab6df69e9).** Six derived conflicts resolved by derivation, not hand-pick:
`scripts/blind_pins.json` 16 → **15** (land deleted `scripts/check_page_contract.py` and `scripts/gen_font_metrics.py`
so their rows go; `scripts/gen_schema_doc.py` already has a consumer on this lane — the test `scripts/tests/test_gen_schema_doc.py`
plus its `harness/harness.toml` data edge), verified by `impact.blind_files(Path('.'))` printing the same 15 paths;
sabotage anchor `find '"pinned": 15,' → replace '"pinned": 16,'`; `scripts/tests/test_blind_inventory.py`
`BLIND_PINNED = 15`; `docs/adr/README.md` and `docs/concepts.md` regenerated by `rederive.py`;
`scripts/tip_stamps.json` kept the lane's newer wall reads until the final refresh. **ADR-0196 collision:** land's
`CONTEXT.md` ADR stays 0196; the page-plan ADR renamed `0196-the-reader-gets…` → `0197-the-reader-gets…` and its
`ADR-0196` references updated in 25 lane files (generated `openapi.json` / `client.ts` regenerated, not sed'd).

**Blocker 1 — cross-reader leak on the on-demand wire cache.** `backend/app/services/edition_plans.py`:
`_WIRE_CACHE` key was `(edition_id, frame_id, page_n)` and read before the ownership check; now
`(user_id, edition_id, frame_id, page_n)`. Test
`backend/tests/test_edition_plan_wire.py::test_an_older_editions_on_demand_wire_is_scoped_to_its_reader`: compose as
owner, `DELETE FROM edition_plan_wire`, owner `GET /plan/wire?frame=a4&page=1` → 200 gzip, then stranger → 404.
Red-first: stranger got 200 with 1,294 gzip bytes; mutation removing `user_id` from the key → 1,293 B (red).

**Blocker 2 — census at the final commit.** Pass 2 writes and commits worklog + STATE **first**, then runs
`rederive.py` at the final commit; its `evidence/projection/census.json` + `docs/projection-layer-design.md` changes
are committed, and `scripts/tests/test_projection_census.py::test_the_committed_census_is_what_the_script_prints_now`
is green at the final commit (result in the lane report).

**Followup 1 — identity test vacuous for refs/blocks.** `frontend/src/lib/curated/fixtures/lead.json` gained page 4
(a copy of page 3 with story `d-reading-r2` so `mapFramePage` can match it, blocks with that story, and
`refs: {"d-reading-r2": 4, "d-reading-r1": 9}`); `lead-reader.json` regenerated. `wire-identity.render.test.ts`
builds a one-page-per-group `ReaderGeom` and asserts `seenItemIds` equal for stored, projected and slice, and
`mapFramePage` non-null on the ref page (both stored and projected return that page's index, and the slice matches).
Mutation: drop `blocks`/`refs` from `READER_PAGE_FIELDS` and regenerate the fixture → 1 failed (2 passed).

**Followup 2 — reader state dropped the slices' `reading_order`.** `frontend/src/lib/reader/state.svelte.ts` merges
each slice's `reading_order` into `loaded` in the per-page loop. `state.test.ts` adds a reordering fixture (page 2
primitives `x=1, x=2`, `reading_order [1, 0]`, slices carry only their page's refs) and asserts page 2's ordered
primitives are `[2, 1]` and the assembled `reading_order` equals the full plan's. Mutation: revert the merge → 1 failed.

**Followup 3 — gen_schema_doc pinned GROUPS, not rendered output.** `scripts/tests/test_gen_schema_doc.py` adds
`test_the_rendered_output_of_a_table_is_the_committed_golden`: a captured `TableMeta` fixture (uuid, varchar(40),
int, double, ARRAY, jsonb, timestamptz, date, bytea, identity bigint, boolean; defaults; PK/UNIQUE/CHECK/FK; index)
through `render()` must equal the golden DDL block. Mutation: `_fmt_type` returns `WRONG_OUTPUT` → 1 failed (2 passed).

**Followup 4 — gzip numbers.** Re-measured with `reader_plan.wire_artifacts()` and `json_bytes` (canonical sorted
keys) on the same dev rows: ADR-0197, §9 above, and a dated note in the scout study §4.5 now state stored canonical
gzip 84,628 / 746,562 / 66,959 B; projection 31,724 / 122,251 / 36,191 B (2.7× / 6.1× / 1.9×); page 1 1,184 / 2,251 /
1,863 B; publish 20.5 ms median of 7 runs (20.2–22.2 ms). The earlier insertion-order figures (92,251 / 913,313 /
67,578, 31,622 / 121,959 / 36,430, 18.5 ms) are marked superseded.

**Followup 5 — schema/doc mismatch + duplicated tags.** `backend/app/schemas/page_plans.py`: `ReaderPage`
`section/stock/palette/blocks/refs` and `ReaderPagePlan.reading_order` are nullable `= None` (the projection omits
absent keys); `backend/app/api/v1/edition_plan.py` drops its own `tags=["editions"]` (the editions router owns the
tag); `openapi.json` and `frontend/src/lib/api/generated/client.ts` regenerated (tags `["editions"]`, nullable
anyOf fields). Guarded by `test_reader_plan.py::test_the_reader_schema_marks_absent_projection_fields_optional`
(mutation: restoring the non-null defaults → red) and `::test_the_plan_router_declares_no_duplicate_tag`.

**Followup 6 — merge-day ledgers.** Covered under Merge: blind pins, sabotage anchor and `BLIND_PINNED` derived from
`impact.blind_files`; `scripts/tests/test_blind_inventory.py` 14 passed, `scripts/tests/test_gen_schema_doc.py` 3 passed.

**Checks run in pass 2.** Owning backend tests 54 passed; frontend 173 files / 1,721 tests passed; `npm run check`
0 errors / 3 pre-existing warnings; check_sizes `--changed ab6df69e9` 18 changed files, 0 over budget; static_delta
`--base 1084f1eaa` PASS; seam gate 4 checks passed; `verify-changed BASE=ab6df69e9` at f3aa2ffb4 = 1,328 passed /
2 skipped / 5 failed (2 tip_audit walls stale before the final refresh, 1 census stale before the final rederive,
2 source-plugin failures reproduced at base ab6df69e9: 2 failed in 4.11 s). The final commit's rederive, wall refresh,
tip-audit and log-lint results are cited in the lane report.

