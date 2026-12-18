# plan-gzip-q-precedence-1 — worklog

## LOG

```jsonl
{"t": "2026-12-17T22:22:44-05:00", "stamp": "observed", "why": "lane start"}
{"t": "~21:52", "stamp": "derived", "cmd": "read brief and pass4 review; read edition_plan.py, http_caching.py, httpCache.ts, tests", "exit": 0, "why": "recon"}
{"t": "~21:55", "stamp": "derived", "cmd": "git coworktree add -b lane/plan-gzip-q-precedence-1 /tmp/wt-pgq1 origin/land/final5", "exit": 0, "why": "lane worktree"}
{"t": "~21:56", "stamp": "derived", "cmd": "create tdt_pgq1_test and alembic upgrade head to 000000000043", "exit": 0, "why": "test database"}
{"t": "2026-12-17T21:58:17-05:00", "stamp": "observed", "cmd": "pytest backend/tests/test_edition_plan_wire.py -k q_values", "exit": 1, "why": "red: gzip;q=0 answered Content-Encoding gzip"}
{"t": "2026-12-17T21:58:22-05:00", "stamp": "observed", "cmd": "pytest backend/tests/test_edition_read_path.py -k middleware", "exit": 1, "why": "red: middleware re-compressed gzip;q=0"}
{"t": "~21:59", "stamp": "derived", "cmd": "implement accepts_gzip, _AcceptEncodingPreference, frontend precedence", "exit": 0, "why": "green fix"}
{"t": "2026-12-17T21:59:24-05:00", "stamp": "observed", "cmd": "npx vitest run src/lib/server/httpCache.test.ts", "exit": 0, "why": "5 passed"}
{"t": "~22:00", "stamp": "derived", "cmd": "pytest test_edition_plan_wire.py test_edition_plan_api.py test_edition_read_path.py", "exit": 0, "why": "28 passed"}
{"t": "2026-12-17T22:00:49-05:00", "stamp": "observed", "cmd": "mutation: accepts_gzip back to substring; pytest -k q_values", "exit": 1, "why": "red: gzip;q=0 identity asserted no CE"}
{"t": "2026-12-17T22:00:56-05:00", "stamp": "observed", "cmd": "mutation: drop _AcceptEncodingPreference; pytest -k q_values or middleware", "exit": 1, "why": "red: both q-value tests failed"}
{"t": "2026-12-17T22:01:02-05:00", "stamp": "observed", "cmd": "mutation: frontend acceptsGzip old loop; npx vitest", "exit": 1, "why": "red: gzip;q=0, * expected false got true"}
{"t": "~22:22", "stamp": "derived", "cmd": "git merge origin/land/final5 (9c079cb3b); resolved STATE.md", "exit": 0, "why": "floor moved"}
{"t": "~22:23", "stamp": "derived", "cmd": "pytest owning three files on merged tree", "exit": 0, "why": "28 passed"}
{"t": "~22:24", "stamp": "derived", "cmd": "verify-static-changed BASE=9c079cb3b; check-sizes-changed; static_delta; seam", "exit": 2, "why": "fixed one stale doc citation; vulture 8 NEW reproduced on base; sizes/static/seam green"}
{"t": "2026-12-17T22:25:47-05:00", "stamp": "observed", "cmd": "npx vitest run httpCache.test.ts plan server.test.ts hooks.server.test.ts", "exit": 0, "why": "3 files, 23 passed"}
{"t": "~22:30", "stamp": "derived", "cmd": "uv run python scripts/rederive.py at 5fb0967dd", "exit": 0, "why": "size/adr/concepts/census/quotes/report pins green; walls-refresh re-read parameter-proofs 80.9 s and scenarios 8.6 s, recorded tip_stamps at 5fb0967dd"}
{"t": "~22:38", "stamp": "derived", "cmd": "uv run python scripts/rederive.py at 99c615c1a", "exit": 0, "why": "all pins green; walls-refresh re-read sabotage 60/60 guards in 248.9 s and signed tip_stamps at 99c615c1a"}
```

**Wall clock:** ~21:52 → ~22:35 (~43 min, including a connection-blip pause)   **Commands:** ~25   **Guarded seconds:** unknown
**Tip at start:** dc03238a2   **Tip at end:** see final commit on lane/plan-gzip-q-precedence-1   **Files touched:** 11 tracked

## 1. Where I started, and why there
Pass4 review followup 1 (`reviews/page-plan-wire-1-pass4.json`): direct API `GET /v1/editions/{id}/plan`
with `Accept-Encoding: gzip;q=0, identity` answered 200 `Content-Encoding: gzip` and the gzip-byte
strong ETag because `backend/app/api/v1/edition_plan.py::_wants_gzip` tested the raw `gzip` substring.
The premise that frontend `acceptsGzip` already had the same precedence was false for `gzip;q=0, *`
(it returned true); aligned it in the same commit.

## 2. The recon that paid, and the recon that did not
- Paid: reading `edition_plan.py`, `http_caching.py`, `httpCache.ts`, `test_edition_plan_wire.py`,
  `test_edition_read_path.py` and inspecting installed Starlette 1.7.0 `GZipMiddleware.__call__`.
  Starlette selects gzip on `"gzip" in Accept-Encoding`, so fixing only `_wants_gzip` would let the
  middleware re-compress the identity plan (wrong bytes, mismatched strong ETag).
- Did not pay: assuming local Postgres on 5433 from the brief; used local 5432 `dailytea` role,
  created `tdt_pgq1_test`, migrated to head `000000000043`. ~2 min.
- No existing test imported `_wants_gzip`; endpoint tests own the behavior, no helper unit test added.

## 3. Decisions, and what decided them
- One Python parser `app.http_caching.accepts_gzip` (+ `_q_value`): explicit `gzip` outranks `*`;
  `gzip;q=0` and `gzip;q=0, identity` and `gzip;q=0, *` are identity; `*` and `gzip;q=0.5` are
  gzip; absent header is identity. Removal of `_wants_gzip` leaves one owner.
- Outer `_AcceptEncodingPreference` middleware in `app/http_compression.py` rewrites a refused
  `Accept-Encoding` to `identity` before the stock `GZipMiddleware`, so all middleware-compressed
  JSON reads honour q=0 too; route and middleware see one decision.
- Frontend `acceptsGzip` aligned to the same explicit-vs-wildcard rule with vitest cases; this
  corrects the brief's premise and keeps the reader route and API from drifting.
- `docs/auth-and-api.md` documents the q-value rule; `docs/composition-engine.md` citation updated
  from `edition_plan.py:157-190` to `:147-180` after deleting `_wants_gzip` shifted lines.
- Strong per-coding ETag rule and 304 behaviour kept unchanged; owned by existing tests plus the new
  q-value 304 assertions.

## 4. Dead ends, with their price
- Tried to rely on the brief's `tea_test@127.0.0.1:5433`; no server there, ~2 min to switch to local
  5432 and create/migrate a disposable DB.
- Expected `verify-static-changed` to be green after the fix, but vulture @60 reported 8 NEW findings
  (pre-existing at new floor 9c079cb3b, including `edition_plan.py` decorator names and
  `reader_plan.py` fields); reproduced identical 8 findings on clean base `/tmp/rev-llp-merge`
  with `scripts/vulture_ratchet.py`, so not ours. The citation sweep did catch one real stale range
  caused by deleting 10 lines; fixed.
- Worktree symlink `frontend/node_modules` pointed at a removed `/private/tmp/wt-ad2` target;
  repointed to the main clone's `node_modules` to run vitest again (~1 min).

## 5. What I could not find
- Whether the pre-existing vulture baseline is intentionally stale at `9c079cb3b` or an environment
  artifact: 8 baseline removals + 8 NEW findings reproduce on a clean base tree, so the ratchet red
  is not caused by this lane; I left the baseline untouched.

## 6. Where I waited
- Connection blip between commits; resumed ~18 min later. No lock waits.

## 7. What I would delete, and what I would keep
- Delete `_wants_gzip` (done): one shared `accepts_gzip` rule now owns the header for route and
  middleware. Keep the per-coding strong ETag rule: identity bytes and gzip bytes have distinct
  tags, and the 304 still compares weakly.

## 8. What I would tell the next lane, in three lines
- Starlette's stock `GZipMiddleware` still matches the raw `gzip` substring; the outer
  `_AcceptEncodingPreference` is what makes q=0 hold for every API JSON read, not only `/plan`.
- `Accept-Encoding` q-values: explicit `gzip` outranks `*`; `*;q=0` alone refuses gzip.
- If you touch `edition_plan.py` line counts, update `docs/composition-engine.md:426`'s citation;
  the static doc-citation sweep checks ranges.

## 9. Honest numbers
- Owning tests: 28 passed in 13.41 s on merged tree (evidenced, pytest output in run log).
- Mutation runs: three red mutations at 21:58–22:01 (evidenced, pytest/vitest output lines in LOG).
- Hold time on new floor merge + re-checks: ~5 min (unevidenced estimate).
- No performance change: one header parse per request replaced by equivalent O(tokens) parse
  (evidenced by inspection; not benchmarked — request header sizes are tiny).
- Rederive at 5fb0967dd: walls-refresh re-read two stale walls — parameter-proofs 17/17 in 80.9 s,
  scenarios 49 cases in 8.6 s — and signed tip_stamps at 5fb0967dd (evidenced, log output).
- Rederive at 99c615c1a: all pins green; stale sabotage wall re-read 60/60 guards in 248.9 s and
  signed tip_stamps at 99c615c1a (evidenced, log output).

## 10. Tools I did not use, and why
- `make find` — not_used (named files and grep were enough)
- `make explain` — not_used (Makefile recipes read directly)
- `make cost` — not_used (tests were seconds; no big suite run)
- `make verdict` — not_run (not in the brief's check list; no claim bought)
- `make lanes` — not_used (single lane worktree)
- `verify-fast` — not_run (forbidden in this lane)
- `verify-full` — not_run (forbidden in this lane)
- `land-suite` — not_run (forbidden in this lane)
