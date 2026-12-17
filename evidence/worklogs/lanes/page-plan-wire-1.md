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
