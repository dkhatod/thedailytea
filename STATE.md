# STATE — lane read-path-1 (visible SSR first sheet, HTTP caching/304, content-visibility, fonts, by-number lookup, speculation)

Base = `origin/land/final5` @ `34d5c55b4`; worktree `/tmp/wt-rp1`; branch `lane/read-path-1`;
brief `harness-local/agent-workflow/briefs/read-path-1.md`; audit
`harness-local/agent-workflow/records/studies/read-path-scout-2026-12-17.md` (§7–§9).

## Approach (one paragraph)

Make the reader's first frame the SSR paper instead of the dark desk: drop the
`html[data-js] .edition-fallback` hiding rules, preload the curated plan and first-frame faces in the
edition route's head, start the plan fetch in parallel with JS, and let the hydration handoff keep the
rendered fallback until the plan is ready. Cache the immutable reads properly: API `_etag_body` honours
`If-None-Match` → 304 (detail/plan/list/cuts) with `Vary`; SvelteKit `hooks.server.ts` gzips HTML and
sets `ETag` + `Cache-Control: private, max-age=300, stale-while-revalidate=86400` + `Vary`; the plan
route gains `ETag` + 304 + `immutable`; FastAPI gets `GZipMiddleware` for the internal hop. Offscreen
curated sheets get `content-visibility: auto` + `contain-intrinsic-size` (first spread stays ready),
curated faces go `font-display: swap` and the two house faces preload on curated editions, page-1
picture gets `fetchpriority="high"`. Replace the list-scan `findEdition` with a by-number API route
(`/v1/profiles/{id}/editions/by-number/{number}`) and add a moderate speculation-rule prefetch for the
one neighbouring edition. Measured before/after with a probe script.

## Next command

Write red-first tests: `backend/tests/test_edition_read_path.py`, `frontend` unit tests for by-number
lookup, plan route ETag/304, head hints, Picture fetchpriority, CSS fallback visibility; then implement.

## Last thing that worked

- `git coworktree add -b lane/read-path-1 /tmp/wt-rp1 origin/land/final5` (base 34d5c55b4).
- Backend DB tests run when `TEST_DATABASE_URL` points at a fresh migrated DB:
  `dailytea_rp1_test` created + `alembic upgrade head`; `test_edition_plan_api.py` 13 passed in 7.3 s.
- `make brief-check BRIEF=...` → exit 2 (brief has no premise table; refusal, not a pass).
