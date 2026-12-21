# plan-gzip-q-precedence-1-pass2 — worklog

## LOG

```jsonl
{"t": "2026-12-17T23:59:35-05:00", "stamp": "observed", "why": "lane start"}
{"t": null, "stamp": "none", "cmd": "read pass2 brief, review, prior brief/worklog/STATE, http_compression.py, http_caching.py, httpCache.ts, tests, docs/auth-and-api.md", "exit": 0, "why": "recon"}
{"t": null, "stamp": "none", "cmd": "git coworktree add -b lane/plan-gzip-q-precedence-1-pass2 /tmp/wt-pgq1p2 lane/plan-gzip-q-precedence-1; merge origin/land/final5 (already ancestor 9c079cb3b)", "exit": 0, "why": "lane worktree"}
{"t": "2026-12-18T00:04:30-05:00", "stamp": "observed", "cmd": "pytest targeted middleware/wildcard/q-value nodes + npx vitest run src/lib/server/httpCache.test.ts before fix", "exit": 1, "why": "red: 3 backend failed in 1.21 s; frontend grammar test failed"}
{"t": "2026-12-18T00:05:14-05:00", "stamp": "observed", "cmd": "pytest targeted 3 nodes; npx vitest run src/lib/server/httpCache.test.ts after fix", "exit": 0, "why": "green: 3 passed in 1.37 s; 6 passed"}
{"t": "2026-12-18T00:05:54-05:00", "stamp": "observed", "cmd": "pytest backend/tests/test_edition_plan_wire.py backend/tests/test_edition_plan_api.py backend/tests/test_edition_read_path.py -q; vitest httpCache.test.ts hooks.server.test.ts plan/[frame]/server.test.ts", "exit": 0, "why": "29 passed in 11.43 s; 24 passed / 3 files"}
{"t": "2026-12-18T00:06:29-05:00", "stamp": "observed", "cmd": "git commit -m 'fix(read-path): normalise accepted Accept-Encoding to gzip and tighten q-value grammar' -> bc51e1c6f", "exit": 0, "why": "commit"}
{"t": "2026-12-18T00:06:45-05:00", "stamp": "observed", "cmd": "mutation 1: _AcceptEncodingPreference refusal-only; pytest middleware + wildcard tests; git checkout -- backend/app/http_compression.py", "exit": 1, "why": "red: 2 failed in 0.90 s"}
{"t": "2026-12-18T00:06:50-05:00", "stamp": "observed", "cmd": "mutation 2: frontend quality() back to Number; npx vitest run src/lib/server/httpCache.test.ts; git checkout -- frontend/src/lib/server/httpCache.ts", "exit": 1, "why": "red: 1 failed / 6 tests"}
{"t": "2026-12-18T00:07:00-05:00", "stamp": "observed", "cmd": "mutation 3: Python _q_value back to float; pytest test_the_plan_honours_accept_encoding_q_values; git checkout -- backend/app/http_caching.py", "exit": 1, "why": "red: 1 failed in 0.52 s at gzip;q=.5"}
{"t": "~00:07", "stamp": "derived", "cmd": "make verify-static-changed BASE=9c079cb3b", "exit": 2, "why": "vulture @60 floor red: 8 NEW + 8 stale after doc sweeps/lint green"}
{"t": "~00:07", "stamp": "derived", "cmd": "make check-sizes-changed BASE=9c079cb3b; make verify-static-delta BASE=9c079cb3b; uv run harness/bin/harness.py check --fail-on-seam --base 9c079cb3b", "exit": 0, "why": "sizes 5 changed 0 over; static_delta PASS; seam exit 0"}
{"t": "~00:08", "stamp": "derived", "cmd": "clean floor worktree 9c079cb3b: /tmp/wt-pgq1p2/.venv/bin/python scripts/vulture_ratchet.py; git worktree remove --force /tmp/pgq-base-check", "exit": 1, "why": "same 8 NEW + 8 stale pre-existing at floor"}
```

**Wall clock:** ~23:58 → see final commit   **Commands:** ~35   **Guarded seconds:** unknown
**Tip at start:** `1f015dc35` (floor `9c079cb3b` already ancestor)   **Tip at end:** see final commit on `lane/plan-gzip-q-precedence-1-pass2`   **Files touched:** 7 tracked code/doc + worklog/STATE (+ generated pins if rederive moves them)

## 1. Where I started, and why there
Pass2 review blocker: `_AcceptEncodingPreference` only rewrote **refused** `Accept-Encoding` to `identity`; accepted headers without literal lowercase `gzip` (`*`, `br, *`, `*;q=0, gzip;q=0.5`, `GZIP`) fell through to stock Starlette `GZipMiddleware`, which tests `"gzip" in Accept-Encoding` raw. Live probe on `/v1/editions/{id}` with `*` returned identity while `accepts_gzip('*')` is True and `docs/auth-and-api.md:155-158` promised gzip. Followups: frontend `quality()` accepted `gzip;q=0x1` as true via JS `Number`, Python `float` rejected it; vulture floor red pre-existing.

## 2. The recon that paid, and the recon that did not
- Paid: reading `backend/app/http_compression.py`, `http_caching.py`, `frontend/src/lib/server/httpCache.ts`, the owning tests and `docs/auth-and-api.md`; confirmed middleware order (`_AcceptEncodingPreference` added after `GZipMiddleware`, so outermost) and that route `/plan` and middleware both call `accepts_gzip`.
- Paid: checking both q-value parsers side by side; constrained Python `_q_value` and frontend `quality()` to RFC 9110 qvalue grammar (`0[.ddd]` / `1[.000]`) with trimmed value and mirrored cases.
- Did not pay: brief example DB at `127.0.0.1:5433` has no server; reused local 5432 disposable DB `tdt_pgq1_test` at alembic head `000000000043` (no migration wait).
- Did not pay: `/private/tmp/rev-tapa1-base` was gone; made a clean detached floor worktree with `git coworktree add --detach /tmp/pgq-base-check 9c079cb3b`, reproduced vulture, removed it.

## 3. Decisions, and what decided them
- Normalise every **present** `Accept-Encoding` header once in `_AcceptEncodingPreference`: `accepts_gzip(header)` true -> `gzip`, false -> `identity`; absent stays absent. Stock middleware now sees the literal token it understands, and route and middleware see one coding decision.
- Keep one Python parser `accepts_gzip` (`http_caching.py`); `_q_value` now `re.fullmatch` over `0(.[0-9]{0,3})?` or `1(.0{0,3})?`; malformed/out-of-range reads as 0. Frontend `quality()` uses the same grammar and trims the value to mirror Python; `0x1`, `.5`, `0.1234`, `1.001`, `2` are identity in both.
- Added middleware tests for accepted wildcard/case/precedence headers and an httpx proof that `*` gives gzip on edition read (weak shared ETag) and strong gzip ETag on `/plan`; extended the plan q-value test with mirrored grammar cases.
- Docs updated in `docs/auth-and-api.md`: named `*`, `GZIP`, `gzip;q=0.5` and the normalisation before stock `GZipMiddleware`.
- Did not touch vulture baseline; floor red is owned by integration/floor lanes.

## 4. Dead ends, with their price
- Brief/review noted both parsers previously accepted `.5`; RFC 9110 qvalue grammar does not, so tightened both to reject it (and 4-digit q values) instead of widening JS to hex/float syntax. Cost ~0, caught by mirrored tests.
- `make verify-static-changed BASE=9c079cb3b` exits 2 at vulture @60 (8 NEW + 8 stale) after doc sweeps and lint are green; identical 8 NEW reproduced on clean floor worktree `/tmp/pgq-base-check` at 9c079cb3b. Not fixed here per brief.
- No lock waits.

## 5. What I could not find
- Nothing blocked; the floor vulture drift has no single-owner reason in this lane (review and clean-base reproduction agree it is inherited at 9c079cb3b).

## 6. Where I waited
- No waits; owning tests 11.43 s, mutation checks <1 s each.

## 7. What I would delete, and what I would keep
- Deleted the old float/JS-Number q-value parsers (replaced by one RFC grammar in each language); kept `accepts_gzip` as the single owner and the strong per-coding ETag rule unchanged.

## 8. What I would tell the next lane, in three lines
- Stock Starlette `GZipMiddleware` still tests raw `"gzip" in Accept-Encoding`; `_AcceptEncodingPreference` normalises accepted headers to `gzip` first, so wildcard/case/q-precedence work on every middleware-compressed read.
- Both Python `_q_value` and frontend `quality()` accept only RFC 9110 `0[.ddd]`/`1[.000]`; malformed literals (`0x1`, `.5`, `0.1234`, `1.001`) are identity in both — keep the mirrored cases if you change either.
- Vulture @60 is red at floor `9c079cb3b` (8 NEW + 8 stale) and reproduces on a clean base; do not fix it in a read-path lane, floor-reds/ci-green-after-land74 own it.

## 9. Honest numbers
- Owning tests: 29 passed in 11.43 s (3 files: `test_edition_plan_wire.py`, `test_edition_plan_api.py`, `test_edition_read_path.py`); frontend 24 passed / 3 files in 214 ms (evidenced, run logs).
- Red before fix: 3 backend failed in 1.21 s; frontend grammar test failed (evidenced `/tmp/pgq_red.log`, vitest output). Targeted green after fix: 3 passed in 1.37 s; frontend 6 passed.
- Mutations red: (1) middleware refusal-only -> 2 failed in 0.90 s; (2) frontend `Number` -> 1 failed / 6 tests; (3) Python `float` -> 1 failed in 0.52 s at `gzip;q=.5` (evidenced logs).
- `check-sizes-changed BASE=9c079cb3b`: 5 changed file(s) checked, 0 over budget, 0 over ceiling. `verify-static-delta`: PASS (0 introduced/pre-existing/fixed across ruff/format/pyrefly/sizes). Seam: exit 0, no seam touches detected.
- `verify-static-changed BASE=9c079cb3b`: exit 2 only at vulture @60 (8 NEW + 8 stale); pre-existing reproduced on clean floor (evidenced).
- Rederive/tip-audit/log-lint at final commit: see final report/STATE.

## 10. Tools I did not use, and why
- `make find` — not_used (named files and grep were enough)
- `make explain` — not_used (Makefile recipes read directly)
- `make cost` — not_used (owning tests were 11.43 s; no big suite)
- `make verdict` — not_run (not in brief's check list; no claim bought)
- `make lanes` — not_used (single lane worktree)
- `verify-fast` — not_run (forbidden in this lane)
- `verify-full` — not_run (forbidden in this lane)
- `land-suite` — not_run (forbidden in this lane)
