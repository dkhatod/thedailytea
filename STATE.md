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

**Checks so far.** Owning backend 11 files / 83 passed; owning vitest 5 files / 48 passed + identity 2 / 7;
`read-path.e2e.ts` 3 passed; `npm run check` 0 errors / 3 pre-existing warnings; sizes 0 over (20 changed files);
static-changed green. Final clean-tree rederive (walls refresh), verify-changed BASE=682f0295c, static delta, seam,
`tip_audit --require-tip`, census test and log-lint are cited in the lane report at the final commit.

**Next command.** Commit this worklog + STATE + census; run `uv run python scripts/rederive.py` on the clean tree
(refreshes report + the 4 wall stamps), commit stamps/report, rederive clean again, then
`scripts/tip_audit.py --require-tip` (only red = lander's `suite_green.json`), `scripts/tests/test_projection_census.py`,
`worklog_lint.py`, `make verify-static-changed BASE=682f0295c`, `make verify-static-delta BASE=682f0295c`, seam and
`make verify-changed BASE=682f0295c`.
