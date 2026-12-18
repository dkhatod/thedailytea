# plan-gzip-q-precedence-1 — worklog

**Lane:** `lane/plan-gzip-q-precedence-1` from `origin/land/final5` @ `dc03238a2`; worktree
`/tmp/wt-pgq1`. Skip OptMem. No merge/push; land-suite/verify-fast/verify-full never run.

## Where this started
Pass4 review followup 1 (`reviews/page-plan-wire-1-pass4.json`): direct API `GET /v1/editions/{id}/plan`
with `Accept-Encoding: gzip;q=0, identity` answered 200 `Content-Encoding: gzip` and the gzip-byte
strong ETag because `backend/app/api/v1/edition_plan.py::_wants_gzip` tested the raw `gzip` substring.
The SvelteKit reader path was reported unaffected.

## Approach (one paragraph, before the code)
Parse Accept-Encoding q-values in one shared Python rule (`app.http_caching.accepts_gzip`) with RFC 9110
explicit-vs-wildcard precedence and use it from both the plan route and an outer middleware that shields
Starlette's substring-matching `GZipMiddleware`; second user is any compressed API JSON read
(`GET /v1/editions/{id}`), and the command that would refute it is the new q-value test returning
`Content-Encoding: gzip` or a mismatched ETag for `gzip;q=0, identity`. The brief's premise that
frontend `acceptsGzip` already had this precedence was false for `gzip;q=0, *`; aligned it too.

## Recon that paid
- Read `edition_plan.py`, `http_caching.py`, `httpCache.ts`, `test_edition_plan_wire.py`,
  `test_edition_read_path.py` and pass4 review followup 1 before editing.
- Inspected installed Starlette 1.7.0 `GZipMiddleware.__call__`: it selects gzip on
  `"gzip" in Accept-Encoding`, so fixing only `_wants_gzip` would let the middleware re-compress the
  identity plan (wrong bytes/ETag). Needed the middleware guard in the same fix.

## Recon that did not pay / dead ends
- Local Postgres on 5433 was not running (brief's `tea_test@127.0.0.1:5433`); used local 5432
  `dailytea` role, created `tdt_pgq1_test`, migrated to head `000000000043` (about 2 min).
- No existing test imported `_wants_gzip`; no unit test was added, endpoint tests own the behavior.

## Red → green
- Red: `test_edition_plan_wire.py::test_the_plan_honours_accept_encoding_q_values` failed on
  `gzip;q=0, identity` with `content-encoding: gzip` (body 6437 B gzip, ETag over gzip bytes);
  `test_edition_read_path.py::test_gzip_negotiation_honours_q_values_in_the_middleware` failed on
  `GET /v1/editions/{id}` with `content-encoding: gzip` (>1024 B body).
- Green after: both pass; frontend `httpCache.test.ts` 5/5 including new wildcard cases.
- Mutation proof: reverting `accepts_gzip` to `"gzip" in (header or "").lower()` makes the plan
  q-value test fail on `gzip;q=0, identity` and `gzip;q=0, *` (recorded in final report).

## Where waited / could not find
- Nothing blocked.

## One deletion I believe in
- Removed `_wants_gzip`; one `accepts_gzip` rule now owns the header for route and middleware.

## Three lines for the next lane
- Starlette's stock `GZipMiddleware` still matches the raw `gzip` substring; the outer
  `_AcceptEncodingPreference` is what makes q=0 hold for all API JSON reads, not only `/plan`.
- `Accept-Encoding` q-values: explicit `gzip` outranks `*`; `*;q=0` alone refuses gzip.
- Held the strong per-coding ETag rule: identity bytes get the identity tag, gzip bytes the gzip tag.

## Estimates (all unevidenced unless stated)
- Owning tests runtime: ~1–2 min (evidenced after run).
- Mutation revert check: ~1 min (evidenced after run).
