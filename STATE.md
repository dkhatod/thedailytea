# STATE — lane read-path-1 (visible SSR first sheet, HTTP caching/304, content-visibility, fonts, by-number lookup, speculation)

Base = `origin/land/final5` @ `34d5c55b4` (the sha this lane started from; the ref has since moved);
worktree `/tmp/wt-rp1`; branch `lane/read-path-1`; brief
`harness-local/agent-workflow/briefs/read-path-1.md`; audit
`harness-local/agent-workflow/records/studies/read-path-scout-2026-12-17.md`; worklog
`evidence/worklogs/lanes/read-path-1.md`; probe data
`harness-local/agent-workflow/records/studies/data/read-path-1/{probe.mjs,probe.json}` (in the clone).

## What is done (all committed)

1. **Visible SSR first sheet** — `html[data-js] .edition-fallback` hiding rules removed from
   `frontend/src/routes/layout.css`; the reading-order edition paints before hydration and
   `Reader.svelte` keeps it until the camera has a grid + plan (no dark desk, no new render path).
   `EditionHeadHints.svelte` preloads the curated plan (`as=fetch`, `crossorigin=use-credentials`,
   `media=(min-width: 700px)`) and the two first-sheet curated faces; `state.svelte.ts` fetches the
   plan with `credentials: 'include'` so the preload is reused (probe: plan request start 29.3 → 5.0 ms,
   1 request).
2. **HTTP caching + 304** — `backend/app/http_caching.py` (`etag_body` honours `If-None-Match` → 304,
   `Vary: Accept-Encoding`) used by list/detail/plan/cuts and the new by-number route;
   `backend/app/http_compression.py` adds `GZipMiddleware` (1 KB) for the internal hop;
   `frontend/src/hooks.server.ts` gzips SSR HTML, sets ETag over sent bytes and
   `Cache-Control: private, max-age=300, stale-while-revalidate=86400` on the edition route;
   plan route has ETag + 304 + `private, max-age=31536000, immutable`, gzip level 6.
3. **Rendering cost** — `.curated-sheet` `content-visibility: auto` +
   `contain-intrinsic-size: auto 720px auto 1020px`; `.curated-sheet.is-ready` (current spread) and
   `@media print` visible; `Sheet.svelte` passes `ready` as `is-ready`.
4. **Fonts + LCP** — `scripts/export_faces.py` + `curated-fonts.css` now `font-display: swap`;
   house display/body faces preloaded on curated editions; `Picture.svelte` sets
   `fetchpriority="high"` for the eager page-1 picture only.
5. **Lookup/speculation** — `GET /v1/profiles/{id}/editions/by-number/{number}` (1 HTTP call, 3 SQL:
   match + neighbours + recent page; 404 for another reader) replaces the list scan in
   `frontend/src/lib/server/editions.ts`; one `<script type="speculationrules">` prefetch
   (`eagerness: "moderate"`) for the neighbouring older edition only. `fake-api.mjs` answers the new
   route so existing edition e2e tests pass.
6. **Docs/API** — `docs/auth-and-api.md` (§3, History, §5 read path) and
   `docs/composition-engine.md` updated; `make docs-openapi` regenerated `openapi.json` and the TS client.

## Checks run

- Backend owning tests: `pytest backend/tests/test_edition_read_path.py backend/tests/test_read_path_assets.py
  backend/tests/test_edition_api.py backend/tests/test_edition_plan_api.py` → 42 passed (TEST_DATABASE_URL =
  freshly migrated `dailytea_rp1_test`, created for this lane).
- Frontend: `npx vitest --run` → 176 files / 1727 tests passed; `npm run check` → 0 errors, 3 pre-existing
  warnings; e2e `tests/read-path.e2e.ts` + `edition.api` + `edition.curated` + `edition.reads` → 23 passed.
- `make verify-changed BASE=34d5c55b4` → static green; selected pytest 1105 passed / 2 failed
  (`test_source_plugin_add_db.py::test_an_anilist_user_is_added_and_prints_in_the_paper`,
  `test_source_plugin_add_media_db.py::test_a_google_news_search_is_added_and_its_headlines_print` —
  both reproduced on base 34d5c55b4); frontend 54 passed / 3 failed (`src/routes/papers/settings.v5.e2e.ts`
  — reproduced 3/3 on base). Exit 2 is those pre-existing reds, not this lane's files.
- `make check-sizes-changed BASE=34d5c55b4` → 15 changed files, 0 over budget/ceiling (6 at budget, 0 left).
- `make verify-static-delta BASE=34d5c55b4` → PASS, 0 introduced.
- `harness.py check --fail-on-seam --base 34d5c55b4` → passed, 3 seam checks (schema, api — `openapi.json`
  and `edition_lookup.py`).
- `make verify-docs BASE=34d5c55b4` → seam green; `scrub` names 6 pre-existing personal paths in other
  lanes' worklogs (not ours); remaining doc scripts run separately.
- `rederive.py`: census updated; report/stamps need a clean tree (rerun after final commit).
- `make log-lint`: our log has `## LOG` + `§10`; 36 pre-existing tracked logs are red.
- `make tip-audit ARGS=--require-tip`: receipt is the lander's; run at the tip.

## Next command

Commit worklog/STATE/census, run `uv run python scripts/rederive.py` on the clean tree and commit any
report/stamp change, then `make tip-audit ARGS=--require-tip`; no merge, no push.
