# Lane `page-plan-wire-1-pass3` — state

**Where.** Branch `lane/page-plan-wire-1-pass3`, worktree `/tmp/wt-ppw1p3`, on
`lane/page-plan-wire-1-pass2` (08f7cff4c) merged with `origin/land/final5` (682f0295c).

**Done (4 semantic collisions, one design).**
- `backend/app/api/v1/editions.py`: both routers (`edition_lookup_router` + `edition_plan_router`); land's stored-plan
  `GET /editions/{id}/plan` dropped (superseded by the projected/split route; stored row stays the judge view).
- `frontend/src/lib/reader/state.svelte.ts`: merged `credentials: 'include'` **and** `url(name, page?)`; head preload
  `readPathHints.ts` now `${planUrl}?page=1` (the reader's first request) — e2e + state tests assert the reuse.
- ETag/encoding: kept the precompressed stored-bytes stream; **one rule — strong per-encoding ETag over the exact
  bytes sent** (gzip and identity differ), `Vary: Accept-Encoding`, bodiless 304 on `If-None-Match` (tag/list/`*`,
  weak comparison). Aligned API `/plan` (explicit gzip-9, strong over sent bytes), `/plan/wire` (`application/gzip`
  stored bytes, stored strong ETag, `X-Plan-Encoding`), the SvelteKit route (asks the API with `Accept-Encoding:
  identity`, streams bytes, no read-time compression), `httpCache.ts` (`weakEtagFor` removed), and the read-path
  tests/docs. Generic middleware-compressed JSON reads keep `http_caching`'s weak tag across codings (documented).
- Derived/generated: `rederive.py` (size pins, ADR index, concepts, census 96, projection quotes/view, EXPECTED 184,
  reachable), `openapi.json` + `client.ts` regenerated; docs/auth-and-api.md, docs/composition-engine.md, STATE.md
  hand-resolved.
- Minor: owning test population named (11 backend files / 83 passed, worklog §12); study note is a local untracked
  record only (ADR-0197 + §9 carry the numbers); leak `user_id` key mutation, weak-ETag mutation, `credentials`
  mutation all red then restored.

**Checks.** Owning backend 11 files / 83 passed; owning vitest 5 files / 48 passed + identity 2 / 7; `read-path.e2e.ts`
3 passed; `npm run check` 0 errors / 3 pre-existing warnings; sizes 20 changed files / 0 over; static-changed green;
static-delta PASS (0 introduced, 0 pre-existing); seam 4 checks passed; rederive clean: every pin matches, 0/4 walls
stale (sabotage 55/55, parameter-proofs 17/17, scenarios 49, parity 76); tip-audit 77/78 (sole red = lander's
`suite_green.json`); census test 10 passed; log-lint own green; `verify-changed BASE=682f0295c` green (pytest 840
passed / 0 failed / 513 skipped, vitest 26 files / 259 passed, Playwright 3 passed).

**Next command.** Commit this worklog + STATE, run `uv run python scripts/rederive.py` once on the clean tree (pins
match, 0/4 stale), then hand off to re-review `page-plan-wire-1-pass3`. No merge/push done.
