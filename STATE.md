# STATE — lane plan-gzip-q-precedence-1 (direct API /plan honours Accept-Encoding q-values)

Base = `origin/land/final5` @ `9c079cb3b` (merged after f23b7beef; pins to re-derive at the merged tip); branch `lane/plan-gzip-q-precedence-1`; worktree `/tmp/wt-pgq1`;
worklog `evidence/worklogs/lanes/plan-gzip-q-precedence-1.md`. Skip OptMem. No merge/push;
land-suite/verify-fast/verify-full never run.

## Decisions
- One Accept-Encoding parser in `backend/app/http_caching.py` (`accepts_gzip` + `_q_value`):
  explicit `gzip` beats `*`, so `gzip;q=0`, `gzip;q=0, identity` and `gzip;q=0, *` are
  identity; `*`, `gzip;q=0.5` and `*;q=0, gzip;q=0.5` are gzip; absent header is identity.
- `edition_plan.py` calls `accepts_gzip` (the `_wants_gzip` substring helper is gone).
- `app/http_compression.py` adds outer `_AcceptEncodingPreference` middleware that rewrites a
  refused Accept-Encoding to `identity` before Starlette's stock `GZipMiddleware` sees it, so
  identity plan bytes are not re-compressed and keep their identity strong ETag.
- `frontend/src/lib/server/httpCache.ts::acceptsGzip` aligned to the same precedence (the brief
  assumed it already was; `gzip;q=0, *` returned true there, now false) with matching vitest cases.
- `docs/auth-and-api.md` documents the q-value rule; strong per-coding ETags and 304 untouched.

## Last thing that worked
- New red tests failed before the fix (plan q_values: CE gzip; middleware: CE gzip) and pass after:
  `pytest test_edition_plan_wire.py -k q_values`, `test_edition_read_path.py -k 'q_values or middleware'`;
  frontend `npx vitest run src/lib/server/httpCache.test.ts` 5/5.

## Next command
- Run owning tests `test_edition_plan_wire.py`, `test_edition_plan_api.py`, `test_edition_read_path.py`
  against `TEST_DATABASE_URL=postgresql://dailytea:dailytea@127.0.0.1:5432/tdt_pgq1_test` (migrated head);
  then verify-static-changed, sizes, static, seam, rederive at FINAL commit, tip-audit, log-lint.
