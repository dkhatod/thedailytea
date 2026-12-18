# Lane `page-plan-wire-1-pass4` — state

**Where.** Branch `lane/page-plan-wire-1-pass4`, worktree `/tmp/wt-ppw1p4`, on
`lane/page-plan-wire-1-pass3` (488c66d0f) merged with `origin/land/final5` (`d07086b32`).

**Done (the six review followups + the gates the merged land introduced).**
- `backend/app/http_compression.py`: `ApiGZipMiddleware` excludes `/plan/wire` from gzip middleware so
  `encoding=identity` stays identity bytes with its identity strong ETag under `Accept-Encoding: gzip`; the
  gzip wire branch stays stored bytes / `application/gzip` / stored tag / no CE; `_one_vary` collapses
  Starlette's duplicate `Vary: Accept-Encoding` to one token.
- `frontend/src/lib/server/httpCache.ts`: `acceptsGzip` resolves RFC 9110 §12.5.3 specificity (explicit
  `gzip;q=0` beats `*`).
- `backend/tests/test_edition_read_path.py`: restored `test_conditional_list_and_cuts_answer_304` from
  `682f0295c` with weak shared-tag assertions.
- `docs/composition-engine-operating.md`: citations fixed (`editions.ts:112,137-140`,
  `state.svelte.ts:840,843`); `docs/auth-and-api.md`: wire opt-out + one Vary token.
- Worklog pass-3 verify-changed wording corrected (TEST_DATABASE_URL-unset vs fresh-DB 1347/4/2 with 3 base-repro
  failures).
- Vulture false positives whitelisted (lane 6 + land's 10 reproduced on base d07086b32); whitelist data edge
  declared in `harness/harness.toml`, blind pin retired 15→14, sabotage mutant anchored; stale
  `app.curated.fanout -> app.config` ignores removed from `pyproject.toml` (lint-imports 15 kept, seam 4 checks).

**Mutations (all red then restored).** wire bypass (CE gzip under identity tag); Vary dedupe (duplicate token);
`if_none_match_matches` matching (list/cuts 304 test 200!=304); acceptsGzip precedence (`gzip;q=0, *`).

**Checks.** Owning backend 11 files / 86 passed (fresh DB head 0043); vitest 5 + identity/Print 2 files / 60
passed; `read-path.e2e.ts` 3 passed; `npm run check` 0 errors / 3 pre-existing warnings; sizes 0 over;
static delta PASS; verify-static-changed green; seam gate 4 checks passed; rederive clean every pin matches and
0/4 walls stale (sabotage 59/59, parameter-proofs 17/17, scenarios 49, parity 76); tip-audit 81/82 checks pass
(1 red = lander's `suite_green.json` receipt, 0/4 walls stale); log-lint own green; `verify-changed BASE=d07086b32` with fresh DB: pytest
1411 passed / 3 pre-existing failures (base-reproduced) / 2 skipped, vitest 26 files / 264 passed, Playwright 3 passed.

**Next command.** Re-review `page-plan-wire-1-pass4`. No merge/push done.
