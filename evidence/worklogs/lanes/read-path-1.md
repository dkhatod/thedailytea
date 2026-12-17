# read-path-1 — work log

**Wall clock:** 2026-12-17T13:40:00-05:00 → 2026-12-17T14:55:00-05:00 (~75 min)   **Commands:** ~55   **Guarded seconds:** unknown
**Tip at start:** `34d5c55b4` (origin/land/final5 when the lane started)   **Tip at end:** (this commit)   **Files touched:** 39

## LOG

```jsonl
{"t": "2026-12-17T14:38:43-05:00", "stamp": "observed", "why": "lane start"}
{"t": "~13:40", "stamp": "derived", "cmd": "git fetch origin && git coworktree add -b lane/read-path-1 /tmp/wt-rp1 origin/land/final5", "exit": 0, "why": "create the lane worktree at 34d5c55b4"}
{"t": "~13:42", "stamp": "derived", "cmd": "make brief-check BRIEF=harness-local/agent-workflow/briefs/read-path-1.md", "exit": 2, "why": "refused: brief has no premise table (exit 2 = nothing checkable)"}
{"t": "~13:44", "stamp": "derived", "cmd": "dailytea_rp1_test created + alembic upgrade head; pytest test_edition_plan_api.py -q", "exit": 0, "why": "fresh disposable test DB; 13 passed"}
{"t": "~13:47", "stamp": "derived", "cmd": "pytest backend/tests/test_edition_read_path.py -q (red)", "exit": 1, "why": "red-first: 6 failed (304, gzip, by-number 404/401)"}
{"t": "~13:51", "stamp": "derived", "cmd": "npx vitest run (red first)", "exit": 1, "why": "new frontend tests failed before implementation (7 files)"}
{"t": "~13:56", "stamp": "derived", "cmd": "pytest test_edition_read_path.py -q; npx vitest --run", "exit": 0, "why": "backend 8 passed; frontend 176 files / 1727 tests passed"}
{"t": "~14:02", "stamp": "derived", "cmd": "npm run build; probe.mjs RUNS=5 against before (4189) and after (4188)", "exit": 0, "why": "measured TTFB, first-paper frame, FCP/LCP, bytes/encodings, 304s, plan start time, node count"}
{"t": "~14:10", "stamp": "derived", "cmd": "make docs-openapi", "exit": 0, "why": "openapi.json + generated TS client regenerated for the by-number route"}
{"t": "~14:15", "stamp": "derived", "cmd": "make verify-changed BASE=34d5c55b4", "exit": 2, "why": "static green; pytest 1105 passed / 2 failed (AniList+GoogleNews network tests, reproduced on base); e2e 54 passed / 3 failed settings.v5 (reproduced on base)"}
{"t": "~14:20", "stamp": "derived", "cmd": "npx playwright test tests/read-path.e2e.ts src/routes/papers/edition.api.e2e.ts src/routes/papers/edition.curated.e2e.ts src/routes/papers/edition.reads.e2e.ts", "exit": 0, "why": "3 + 20 e2e passed"}
{"t": "~14:30", "stamp": "derived", "cmd": "make check-sizes-changed BASE=34d5c55b4; make verify-static-delta BASE=34d5c55b4", "exit": 0, "why": "15 changed files 0 over budget/ceiling; static_delta PASS"}
{"t": "~14:32", "stamp": "derived", "cmd": "uv run harness/bin/harness.py check --fail-on-seam --base 34d5c55b4", "exit": 0, "why": "3 seam checks passed (schema, api)"}
{"t": "~14:36", "stamp": "derived", "cmd": "make verify-docs BASE=34d5c55b4", "exit": 2, "why": "seam green; scrub names 6 pre-existing personal paths in other lanes' logs"}
{"t": "~14:40", "stamp": "derived", "cmd": "uv run python scripts/rederive.py", "exit": 0, "why": "census.json updated (96 universe); report/stamps skipped on dirty tree"}
{"t": "~14:43", "stamp": "observed", "cmd": "make log-lint", "exit": 2, "why": "our log has LOG+§10; 36 pre-existing tracked logs are red (other lanes)"}
```

## 1. Where I started, and why there

The brief pointed at the scout study (`read-path-scout-2026-12-17.md` §7–§9) and the named files. I
read the study's audit (§4.2–§4.6), adopt-now table (§8 A2–A9) and rejects (§9), then the edition route,
`Reader.svelte`, `layout.css`, `state.svelte.ts`, the plan route, `app.html`, `editions.py`
`_etag_body`, and the edition services/repositories. `make brief-check` refused with exit 2 (no
premise table), so the brief's numbers were treated as the scout's measurements and re-measured.

## 2. The recon that paid, and the recon that did not

- **Paid:** reading `node_modules/@sveltejs/kit/src/runtime/server/respond.js:542-575` — SvelteKit
  answers 304 itself after `handle` returns, comparing its own `etag` header. That let
  `hooks.server.ts` compress and set the ETag over the compressed bytes and still get 304 for free.
- **Paid:** `frontend/src/lib/reader/Reader.svelte:187` — the SSR fallback already stays rendered
  until `reader.mounted && (grid || plan)`, so dropping the CSS hide rule is the whole handoff; no
  new component or hydration guard was needed.
- **Paid:** measuring the first probe run found the fake-api crash (`DETAILS` has null entries) and
  the literal `{hints.speculation}` inside `<script>` (Svelte does not interpolate script text).
- **Paid:** running the probe against a base-commit build in a second worktree (`/tmp/wt-rp1-base`)
  gave honest before numbers on the same machine and fixtures, not just the scout's.
- **Did not pay:** the first `verify-changed BASE=land/final5` resolved to `origin/land/final5`,
  which another lane had moved past 34d5c55b4, selecting 125 unrelated files. The lane's base is the
  sha it started from (`BASE=34d5c55b4`), which selected 88 files and our own changes.
- **Did not pay:** a unit-test shape that renders `+page.svelte` (SvelteKit `$app/navigation` is not
  available in vitest); the pure `editionHeadHints` module + a Playwright smoke test covered it instead.

## 3. Decisions, and what decided them

- **Hide rule removed, not reworked:** `html[data-js] .edition-fallback` had a fixed dark desk and
  `> * { display: none }`. Removing both lets the SSR reading-order edition paint before JavaScript;
  the existing render condition keeps it until the camera has a grid and plan, so hydration replaces
  paper with paper. Reversible in one CSS block.
- **Compress in `hooks.server.ts` with Node `zlib` gzip default level**, not a middleware package:
  SvelteKit 3's hook runs before its own 304 check, so the ETag can be computed over sent bytes.
  Brotli per request was rejected by the study (327 ms on 587 KB).
- **Plan route ETag over the plan JSON** (`etagFor(bytes)`), 304 before gzip, `private, max-age=31536000,
  immutable`, gzip level 6 instead of 9 (14 ms → ~5 ms class on the big plan; +105 B on the 37 KB fixture).
- **Fake API gained the by-number route** so the existing 20 edition e2e tests (which run against
  `tests/fake-api.mjs`) stayed green after `findEdition` was replaced.
- **One backend route** returns `{edition, previous, next, recent, has_more}`: 3 SQL statements
  (match + neighbours + recent page) in 1 HTTP call, replacing 1–5 list pages with up to 100 summaries
  each. SQL lives in `repositories/edition_lookup.py`; service in `services/edition_lookup.py`;
  schema in `schemas/edition_lookup.py`; router included by the editions router (no new import seam
  for `app.main`).
- **Line budgets:** `editions.py` was at 529/529, `main.py` 221/221, `Sheet.svelte` 101/101,
  `Picture.svelte` 205/205, `export_faces.py` 145/145 — new logic moved to new modules; existing files
  stayed at or under budget (0 over in `check-sizes-changed`).
- **Speculation rule is prefetch, not prerender**, one URL (the nearest older edition), eagerness
  `moderate`; it renders through `{@html}` inside `<svelte:head>` because Svelte leaves `<script>`
  text uninterpolated.

## 4. Dead ends, with their price

- **`IN (:prev, :next)` + `SELECT` with trailing comma:** first lookup query had `, FROM` (ProgrammingError)
  — 2 red runs, ~2 min. Fixed with full literal SQL; also cleared ruff S608/I001.
- **Module `Handle` type:** `@sveltejs/kit` does not export `Handle` in Kit 3; it is in
  `@sveltejs/kit/hooks`. ~1 min, caught by `npm run check`.
- **Head hints import alias:** `#lib/*` did not resolve inside the new `.svelte` component in
  svelte-check; relative imports (as existing components use) fixed it. ~1 min.
- **A `make verify-changed` run with the moved `origin/land/final5`** spent ~8 min running 125-file
  selection before being killed; the right base is the lane's start sha. Lesson recorded below.

## 5. What I could not find

No local 60-item dev plan file in this worktree to re-measure the big-plan gzip-6 vs gzip-9 byte
delta; the fixture plan is 37 KB. The scout's 955 KB/92 KB plan numbers remain the scale reference;
the route change is an ETag/304/immutable change, not a projection (that is `page-plan-wire-1`).
A tool that prints the gzip-6/gzip-9 delta and per-request compression ms on the largest stored plan
would have answered it without a dev DB.

## 6. Where I waited

- `make verify-changed` with `BASE=land/final5` (moved ref): ~8 min wall before the 480 s alarm
  killed it; `make verify-changed BASE=34d5c55b4`: 213.8 s (static 9.4 + pytest ~178 s + frontend ~55 s).
- `settings.v5.e2e.ts` reproduces 3 failures on base too (~51 s each run) — not ours; named, not hidden.

## 7. What I would delete, and what I would keep

**Delete:** `html[data-js] .edition-fallback` dark-desk rules — they turned a rendered paper into a
blank screen until JS+plan arrived. **Keep:** `Reader.svelte`'s single condition that keeps the
fallback until the camera has a grid and plan; it made "visible first frame" a CSS deletion instead of
a new render path.

## 8. What I would tell the next lane, in three lines

- `BASE=` is the sha you started from (`git rev-parse HEAD` at coworktree creation), never a moving
  `origin/land/final5`: the tree can move while you work.
- Svelte does not interpolate inside `<script>`; use `{@html}` in `<svelte:head>` for speculation rules.
- Measure with a base-commit build in a second worktree; per-run localhost first-paint noise is
  large (~2x), so use 5 runs and report medians.

## 9. Honest numbers

Probe: `harness-local/agent-workflow/records/studies/data/read-path-1/probe.mjs` + `probe.json`
(copied to the clone's harness-local), 5 runs per route, base build (`/tmp/wt-rp1-base`, port 4189)
vs lane build (port 4188), same fake API(:4180), headless Chromium 1280x900, localhost.

| measure (median of 5) | before | after | delta |
|---|---:|---:|---|
| HTML `/papers/demo/editions/42` identity bytes | 137,543 | 137,732 | +189 B (hints) |
| HTML same, `accept-encoding: gzip` bytes | 137,543 (no encoding) | 22,551 gzip (6.0× smaller) | −115 KB transferred |
| HTML `contract/1` gzip bytes | 656,266 (no encoding) | 72,317 gzip (9.1× smaller) | −584 KB |
| HTML `Cache-Control` / `Vary` | none / none | `private, max-age=300, stale-while-revalidate=86400` / `Accept-Encoding` | — |
| HTML conditional `If-None-Match` | 304/0 B (adapter only, no Cache-Control) | 304/0 B with Cache-Control | — |
| plan `/api/editions/.../plan/a4` gzip bytes | 4,348 (gzip-9, no ETag, `max-age=3600`) | 4,453 (gzip-6, ETag) | +105 B; ETag/304 saves 4,453 B on re-open |
| plan conditional | 200 / 4,348 B | **304 / 0 B**, `private, max-age=31536000, immutable` | — |
| first paper frame visible, `demo/42` | 67.8 ms | 38.2 ms | −29.6 ms |
| first paper frame visible, `contract/1` | 90.6 ms | 72.2 ms | −18.4 ms |
| first paper frame visible, curated `…/3` | 45.0 ms | 30.0 ms | −15.0 ms |
| curated FCP / LCP | 64 / 108 ms | 48 / 80 ms | −16 / −28 ms |
| curated plan request start (Resource Timing) | 29.3 ms | 5.0 ms | preload starts during HTML parse; still 1 request |
| DOM nodes (curated 6 pages) | 386 | 390 | +4 head hint elements; sheets unchanged (content-visibility skips offscreen paint/layout, DOM stays for find-in-page/print) |
| DOM nodes (contract 16 sheets) | 1,970 | 1,970 | 0 |

Evidenced: all rows above (probe.json + `make verify-changed`/`check-sizes-changed`/`static-delta`
receipts). Unevidenced: none entered a total. The plan is tiny in the fixture (37 KB); the 955 KB
plan's 304 saving comes from the same route (before: 200 + 954,887 B on conditional, scout §4.2).

## 10. Tools I did not use, and why

- `make find` — not_known at start; found files by reading the study and paths in the brief.
- `make explain` — not_used; the brief named the checks and HEAD defines them.
- `make cost` — not_needed; no command exceeded a few hundred MB.
- `make verdict` — not_used; no merge/land in this lane.
- `make lanes` — not_used; no shared-file edit with another lane.
