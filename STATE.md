# STATE — lane plan-gzip-q-precedence-1-pass2 (middleware accepts wildcard/case headers; RFC q grammar)

Base = `origin/land/final5` @ `9c079cb3b` (already ancestor of lane start); branch
`lane/plan-gzip-q-precedence-1-pass2`; worktree `/tmp/wt-pgq1p2`; worklog
`evidence/worklogs/lanes/plan-gzip-q-precedence-1-pass2.md`. Skip OptMem. No merge/push;
land-suite/verify-fast/verify-full never run.

## Decisions
- `_AcceptEncodingPreference` normalises every present `Accept-Encoding` through
  `app.http_caching.accepts_gzip`: accepted -> `gzip`, refused -> `identity`; absent stays absent.
  Stock Starlette `GZipMiddleware` now honours `*`, `br, *`, `*;q=0, gzip;q=0.5`, `GZIP` and
  keeps `gzip;q=0, *` identity on `GET /v1/editions/{id}`.
- Python `_q_value` uses RFC 9110 qvalue grammar `0(.[0-9]{0,3})?` / `1(.0{0,3})?` via
  `re.fullmatch`; frontend `quality()` uses the same regex and mirrors trim/parse. Malformed
  `0x1`, `.5`, `0.1234`, `1.001`, `2` are identity in both.
- Tests: middleware wildcard/case matrix + `*` proof on edition (weak shared tag) and `/plan`
  (strong gzip tag); mirrored q-grammar cases in backend and `httpCache.test.ts`; docs sentence
  names normalisation. Vulture floor red documented pre-existing at 9c079cb3b, not fixed.

## Last thing that worked
- Commit bc51e1c6f: owning backend 29 passed in 11.43 s; frontend 24 passed / 3 files in 214 ms.
- Mutations red: middleware refusal-only (2 failed), frontend Number (1 failed), Python float
  (1 failed). Sizes 5 changed / 0 over; static_delta PASS; seam exit 0.
- `verify-static-changed BASE=9c079cb3b` exit 2 at vulture @60: 8 NEW + 8 stale reproduced on
  clean floor `/tmp/pgq-base-check` (removed).
- Rederive at d3ad54ad3: generated pins unchanged after the worklog mention commit; walls-refresh
  re-read two walls (163.7 s + 6.0 s) and signed `scripts/tip_stamps.json` at d3ad54ad3.

## Next command
- Commit `scripts/tip_stamps.json` + STATE; run `make tip-audit ARGS=--require-tip` (expect
  lander suite receipt red only) and `make log-lint` own; report.
