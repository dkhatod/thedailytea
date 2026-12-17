# read-path-1-pass2 — work log

**Wall clock:** 2026-12-17T15:00:00-05:00 → 2026-12-17T15:35:00-05:00 (~35 min)   **Commands:** ~30   **Guarded seconds:** unknown
**Tip at start:** `0ddc4e9c1` (origin/land/final5, merged into lane/read-path-1)   **Tip at end:** (this commit)   **Files touched:** 12
**Brief:** `harness-local/agent-workflow/briefs/read-path-1-pass2.md`   **Review closed:** `harness-local/agent-workflow/reviews/read-path-1.json`
**Worktree:** `/tmp/wt-rp1p2` (branch `lane/read-path-1-pass2`)

## LOG

```jsonl
{"t": "2026-12-17T15:00:00-05:00", "stamp": "observed", "why": "lane start"}
{"t": "~15:02", "stamp": "derived", "cmd": "git fetch -q --all && git coworktree add -b lane/read-path-1-pass2 /tmp/wt-rp1p2 lane/read-path-1", "exit": 0, "why": "worktree from the reviewed lane tip"}
{"t": "~15:04", "stamp": "derived", "cmd": "git merge origin/land/final5", "exit": 0, "why": "two conflicts only (STATE.md, scripts/tip_stamps.json), both resolved to final5 and committed"}
{"t": "~15:06", "stamp": "derived", "cmd": "alembic upgrade head on fresh dailytea_rp1p2_test; pytest backend/tests/test_edition_read_path.py -q (red)", "exit": 1, "why": "red-first: 3 failed (weak ETag detail, gzip/identity shared tag, lookup immutable)"}
{"t": "~15:09", "stamp": "derived", "cmd": "vitest --run httpCache.test.ts hooks.server.test.ts 'routes/api/editions/[id]/plan/[frame]/server.test.ts' (red)", "exit": 1, "why": "red-first: 5 failed (weakEtagFor, plan weak tag, HTML list/* 304)"}
{"t": "~15:13", "stamp": "derived", "cmd": "pytest test_edition_read_path.py test_edition_plan_api.py test_edition_api.py -q", "exit": 0, "why": "40 passed after the weak-ETag + lookup cache fix"}
{"t": "~15:14", "stamp": "derived", "cmd": "mutation: _LOOKUP_CACHE private -> public; pytest -k 'lookup_returns or conditional_list'", "exit": 1, "why": "M4d now RED: lookup test fails on public (was green)"}
{"t": "~15:15", "stamp": "derived", "cmd": "mutation: backend etag_for W/ -> strong; pytest -k 'gzip_and_identity or conditional_detail'", "exit": 1, "why": "2 failed: strong tag shared across codings is caught"}
{"t": "~15:20", "stamp": "derived", "cmd": "vitest owning 3 files", "exit": 0, "why": "18 passed"}
{"t": "~15:21", "stamp": "derived", "cmd": "mutation: plan route weakEtagFor -> etagFor; vitest plan server.test.ts", "exit": 1, "why": "2 failed: per-encoding weak tag test catches a strong tag"}
{"t": "~15:22", "stamp": "derived", "cmd": "mutation: drop hook ifNoneMatchMatches 304 block; vitest hooks.server.test.ts", "exit": 1, "why": "1 failed: list/* 304 test catches the removed hook path"}
{"t": "~15:26", "stamp": "observed", "cmd": "npm run build (base 34d5c55b4 in /tmp/wt-rp1-base and this worktree); RUNS=5 node <shared probe.mjs>", "exit": 0, "why": "portable probe (cwd playwright, default output beside script) re-saved probe.json"}
{"t": "~15:30", "stamp": "derived", "cmd": "make check-sizes-changed BASE=0ddc4e9c1; make verify-static-delta BASE=0ddc4e9c1; harness.py check --fail-on-seam --base 0ddc4e9c1", "exit": 0, "why": "15 changed files 0 over; static_delta PASS after ruff format; seam gate 3 checks passed"}
{"t": "~15:32", "stamp": "derived", "cmd": "npx playwright test tests/read-path.e2e.ts", "exit": 0, "why": "3 passed"}
{"t": "~15:45", "stamp": "derived", "cmd": "make verify-changed BASE=0ddc4e9c1", "exit": 2, "why": "pytest 792 passed / 0 failed / 362 skipped (exit 0); vitest 22 files 224 tests passed; Playwright 54 passed / 3 failed settings.v5 (same 3 reproduced on base /tmp/wt-rp1-base)"}
{"t": "~15:50", "stamp": "derived", "cmd": "uv run python scripts/rederive.py; uv run python scripts/tip_stamps.py --refresh", "exit": 0, "why": "concepts/census/projection quotes rederived; stale walls re-read (sabotage 47/47 BITE 224.3 s, parameter-proofs 17/17 317.7 s, scenarios 49 6.7 s); rederive at final commit: 0 of 4 walls stale"}
{"t": "~15:58", "stamp": "derived", "cmd": "make tip-audit ARGS=--require-tip", "exit": 1, "why": "69/70 checks pass, 0 of 4 walls STALE; the 1 red is the lander's suite receipt (stale at f23be2b0534a)"}
{"t": "~16:00", "stamp": "derived", "cmd": "make log-lint", "exit": 2, "why": "this lane's log clean; 41 pre-existing reds are other lanes' tracked logs"}
```

## What changed, per review followup

1. **Per-encoding ETags (weak, shared by codings).** `backend/app/http_caching.py`: `etag_for` now
   returns `W/"sha256(canonical JSON)"` and `if_none_match_matches` drops `W/` on both sides;
   `frontend/src/lib/server/httpCache.ts` adds `weakEtagFor` and the same two-sided normalization;
   the plan route (`+server.ts`) uses it. Chosen over hashing sent bytes per encoding because the
   backend cannot hash the bytes `GZipMiddleware` will emit without duplicating its
   compression/accept tests, and a 304 on the big plan must not gzip first. The HTML hook keeps a
   strong ETag over the exact bytes it sends (its gzip and identity tags differ). Docs aligned:
   `docs/auth-and-api.md` (weak JSON validator; plan weak; HTML strong split by coding) and
   `docs/composition-engine.md` (plan weak tag, tag/list/`*`).
2. **Lookup cache no longer `immutable`.** `backend/app/api/v1/edition_lookup.py`:
   `_LOOKUP_CACHE = "private, max-age=60"` (payload mixes immutable match + mutable `recent`
   sidebar). Tests now assert `private`, `max-age=60` and **no** `immutable` on the lookup, and
   `private` on list, cuts and plan. Public mutation of `_LOOKUP_CACHE` is red (M4d closed).
3. **HTML 304 list-aware.** `frontend/src/hooks.server.ts` answers `If-None-Match` itself with the
   shared weak comparison for a single tag, a comma list and `*` (SvelteKit's built-in match is
   single-tag only); pinned in `hooks.server.test.ts` (list + `*` -> 304/0 B, stale -> 200) and in docs.
4. **Probe portability.** `harness-local/agent-workflow/records/studies/data/read-path-1/probe.mjs`
   loads playwright through `createRequire(cwd/frontend/package.json)` (or `PLAYWRIGHT_MODULE`),
   defaults output beside the script, and its header states the adapter-node `node build` commands
   for before/after plus why `vite preview` would be misleading (base preview already gzips, 22,470 B).
   Re-saved `probe.json` with `RUNS=5` against base `34d5c55b4` (:4189) and this worktree (:4188),
   fake API (:4180).
5. **Budgets.** Did not touch `editions.py`, `main.py`, `Picture.svelte`, `Sheet.svelte` or
   `export_faces.py`. `check-sizes --changed`: 15 files checked, 0 over budget, 0 over ceiling.

## Numbers re-saved (probe.json, 2026-12-17T20:21:42Z)

| target | route | identity | gzip | ETag | conditional |
|---|---|---|---|---|---|
| before | demo-42 HTML | 200 / 137,541 B / none | (same bytes) | none | — |
| after | demo-42 HTML | 200 / 137,734 B / none | 200 / 22,552 B / gzip | gzip `"x5cHO…"` != identity `"zzJAO…"` | 304 / 0 B |
| before | curated-3 plan | 200 / 37,193 B / none | 200 / 4,348 B / gzip | none | — |
| after | curated-3 plan | 200 / 37,193 B / none | 200 / 4,453 B / gzip | one weak `W/"fD6jk…"` for both codings | 304 / 0 B |

Live checks on the built after server: plan route `ETag: W/"fD6jkYpTh_orQgERZFinxXxEX8LiCUExEHgYQLV0mpE"`;
HTML with `If-None-Match: "other", <etag>` answers 304 / 0 B.

## Checks at the final commit

- `make check-sizes-changed BASE=0ddc4e9c1`: 15 changed files, 0 over budget, 0 over ceiling.
- `make verify-static-delta BASE=0ddc4e9c1`: PASS (0 introduced, 0 pre-existing).
- `uv run harness/bin/harness.py check --fail-on-seam --base 0ddc4e9c1`: 3 seam checks passed (api, schema).
- `make verify-changed BASE=0ddc4e9c1`: pytest 792 passed / 0 failed / 362 skipped (exit 0); vitest
  22 files / 224 tests passed; Playwright 54 passed / 3 failed — the 3 are `settings.v5.e2e.ts`,
  reproduced identically on base `/tmp/wt-rp1-base` (34d5c55b4): 3 failed / 3 passed.
- `uv run python scripts/rederive.py` at the final commit: every pin green, 0 of 4 walls stale.
- `make tip-audit ARGS=--require-tip`: 69/70, 0 of 4 walls STALE; the red is the lander's suite receipt.
- `make log-lint`: this lane's log green; 41 pre-existing reds in other lanes' logs.

## Where I could not be sure

- The backend validator choice (weak over sent-bytes hashing) is a judgement call; a strong
  per-coding tag is possible by compressing inside `etag_body`, at the cost of a gzip on every 304.
- `tip-audit --require-tip` stays red on the lander's suite receipt (expected in a lane).
- The `probe.mjs`/`probe.json` live under the clone's gitignored `harness-local/`, so they are not in
  this lane's diff; the copy in `/tmp/wt-rp1p2/harness-local` was synced.

## 10. Tools I did not use, and why

- `make find` — not_known at start; the review JSON and brief named every file.
- `make explain` — not_used; the brief named the checks and HEAD defines them.
- `make cost` — not_needed; no command exceeded a few hundred MB.
- `make verdict` — not_used; no merge/land in this lane.
- `make lanes` — not_used; no shared-file edit with another lane.

## Three lines for the next lane

- Weak ETag is the cheap correct answer wherever a body may be content-coded downstream; the
  strong tag belongs only where you hash the exact bytes you send (the HTML hook).
- Any route whose payload mixes an immutable row with a list (`recent`, sidebar) must not be
  `immutable`; the lookup route is now `private, max-age=60`.
- SvelteKit's built-in HTML 304 is single-tag only; `hooks.server.ts` now closes the list/`*` gap.
