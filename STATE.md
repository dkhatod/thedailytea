# STATE — lane plan-gzip-q-precedence-1 (direct API /plan honours Accept-Encoding q-values)

Base = `origin/land/final5` @ `9c079cb3b` (merged into the lane after f23b7beef); branch
`lane/plan-gzip-q-precedence-1`; worktree `/tmp/wt-pgq1`; worklog
`evidence/worklogs/lanes/plan-gzip-q-precedence-1.md`. Skip OptMem. No merge/push;
land-suite/verify-fast/verify-full never run.

## Decisions
- One Accept-Encoding parser in `backend/app/http_caching.py` (`accepts_gzip` + `_q_value`):
  explicit `gzip` beats `*`; `gzip;q=0`, `gzip;q=0, identity`, `gzip;q=0, *` are identity;
  `*`, `gzip;q=0.5`, `*;q=0, gzip;q=0.5` are gzip; absent header is identity.
- `edition_plan.py` calls `accepts_gzip`; the `_wants_gzip` substring helper is gone. Strong
  per-coding ETag + 304 rules untouched.
- `app/http_compression.py` outer `_AcceptEncodingPreference` rewrites a refused header to
  `identity` before stock Starlette `GZipMiddleware`, so identity plan bytes keep their identity
  strong ETag and other JSON reads honour q=0.
- Frontend `acceptsGzip` aligned to the same precedence (brief premise corrected) with vitest cases.
- Docs: `docs/auth-and-api.md` q-value rule; `docs/composition-engine.md` citation
  `edition_plan.py:147-180` after line shift.

## Last thing that worked
- Owning tests on merged tree: 28 passed in 13.41 s (test_edition_plan_wire, test_edition_plan_api,
  test_edition_read_path); frontend 3 files / 23 passed; sizes, static_delta, seam green; vulture
  red is 8 pre-existing NEW findings reproduced on base 9c079cb3b; stale doc citation fixed.
- Mutations red: parser back to substring, middleware guard removed, frontend old loop.

## Last thing that worked
- `rederive.py` at commit 231c96ef7 updated concepts (1201 shared / 2737 indexed, new
  `accepts_gzip` with 2 consumers); report/stamps skipped while the tree was dirty.

## Last thing that worked
- `rederive.py` at 5fb0967dd re-read stale walls (parameter-proofs 80.9 s, scenarios 8.6 s) and
  signed `scripts/tip_stamps.json` at 5fb0967dd; every other pin green.

## Last thing that worked
- `rederive.py` at 99c615c1a: every pin green; walls-refresh re-read stale sabotage 60/60 guards
  in 248.9 s and signed `scripts/tip_stamps.json` at 99c615c1a.

## Next command
- Commit `scripts/tip_stamps.json`, worklog and STATE; rerun `rederive.py` on the clean tip
  (expect no changes), then `make tip-audit ARGS=--require-tip` and report.
