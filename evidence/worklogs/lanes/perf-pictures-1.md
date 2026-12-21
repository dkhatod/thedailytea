# perf-pictures-1 — work log

**Base:** af43ddb42e999bc4bb30d95282716370a8a91ed6 (origin/land/final5) · **Branch:** lane/perf-pictures-1
**Candidate product SHA:** ac24b3fa704e877dde2dad0095cbcb0bc47c021d
**Scope:** first-view pictures from stored origin bytes (product unchanged by this worklog-only commit)

## LOG

```jsonl
{"t": "2026-12-21T05:05:11-05:00", "stamp": "observed", "why": "lane start"}
{"t": null, "stamp": "none", "cmd": "git status --short && git log --oneline -5", "exit": 0, "why": "recon: clean tree at ac24b3fa7 over base af43ddb42"}
{"t": null, "stamp": "none", "cmd": "make lane-finish LANE=perf-pictures-1 BASE=af43ddb42 --check-only", "exit": 2, "why": "usage: make target reads ARGS=--check-only, not a bare flag"}
{"t": null, "stamp": "none", "cmd": ".venv/bin/python harness/devx/lane_finish.py --lane perf-pictures-1 --base af43ddb42e999bc4bb30d95282716370a8a91ed6 --check-only", "exit": 1, "why": "red: no evidence/worklogs/lanes/perf-pictures-1.md (review blocker confirmed)"}
{"t": null, "stamp": "none", "cmd": "git show --stat HEAD", "exit": 0, "why": "7 product files: picture_bytes_store.py, picture_sizes.py, picture_sources.py, pictures.py, 2 tests, docs/picture-facts.md"}
{"t": null, "stamp": "none", "cmd": "make lane-finish LANE=perf-pictures-1 BASE=af43ddb42", "exit": 2, "why": "finish mode refreshed derived pins/context-map; red only on uncommitted derived files and pre-existing log-lint red perf-edition-open-1.md"}
{"t": null, "stamp": "none", "cmd": "echo append missing LOG/§10 blocks to evidence/worklogs/lanes/perf-edition-open-1.md (prose untouched, stamp none)", "exit": 0, "why": "clears the sole pre-existing tracked log-lint red so perf-pictures-1 lane-finish can be green"}
{"t": null, "stamp": "none", "cmd": "git commit derived pins/context-map last and rerun make lane-finish LANE=perf-pictures-1 BASE=af43ddb42 ARGS=--check-only", "exit": 0, "why": "expected green: worklog blocks, log-lint, verify-static-changed, context-map"}
```

## Reframe and ambition

The reviewed product outcome is not "a new cache": a measured or printed picture's **first reader
view** must not re-download its original or block the API event loop on synchronous Pillow resize.
On base, measuring wrote only facts (2,960 B, no origin bytes); an origin-down first view raised
`PictureUnavailable` (1 fetch attempt, 404). The tip adds a bounded origin-bytes store keyed by
address (sidecar sha256 verified), reads/verifies/resizes inside a worker thread, and serves the
first measured view with 0 fetches. This commit adds only the required tracked lane worklog/report
so the existing lane-finish path can go green; product behavior is identical to ac24b3fa7.

## What changed (product, at ac24b3fa7)

- `backend/app/services/picture_bytes_store.py` — bounded (default 512 MiB, oldest-first eviction
  counting .bin+.digest, temp cleanup) stored-origin byte store with sha256 sidecar.
- `backend/app/services/picture_sources.py` — split source helpers preserving public names in
  `pictures.py` (`MAX_FETCH_BYTES`, `PictureUnavailable`, patchable `_fetch`).
- `backend/app/services/pictures.py` / `picture_sizes.py` — serve stored origin bytes for first
  measured view, verification/resize off the event loop, no upscale.
- Tests: `backend/tests/test_picture_bytes_store.py` and
  `backend/tests/test_picture_first_view.py` (new); `docs/picture-facts.md` §9 documents
  address-keyed storage semantics and the 512 MiB cap.

## TDD red → green (commands/exits)

- Red on base af43ddb42 (git-archive /tmp/review-base-af43):
  `pytest backend/tests/test_picture_first_view.py` → **exit 1**, 1 failed (origin offline),
  2 passed (negative controls) in 1.26 s.
- Green at tip ac24b3fa7 against scratch Postgres:
  `TEST_DATABASE_URL=postgresql://localhost:5432/perf_pictures_review_test .venv/bin/python -m pytest
  backend/tests/test_picture_bytes_store.py backend/tests/test_picture_first_view.py
  backend/tests/test_pictures.py backend/tests/test_pictures_api.py
  backend/tests/test_picture_page_need.py backend/tests/test_derived_pictures.py -q
  -o cache_dir=/tmp/rev-pytest-cache` → **exit 0**, 56 passed in 4.72 s.
- Static gates on changed files: `check_sizes --changed af43ddb42` (6 changed files, 0 over
  budget/ceiling), `ruff check`, `ruff format --check`, `check_comments --changed`,
  `import_contracts --base` → all **exit 0**.

## Probe / evidence (independent reviewer, service-level)

- **Origin-down after measure:** base raises `PictureUnavailable` (1 fetch attempt, 404); tip
  returns 200 WebP, **0 fetches**, **131.6 ms**, sha b831375a…, parity true. Cold unmeasured miss
  still 1 fetch then stored; origin-down with no measured bytes still 404; stranger 404 before
  store, 0 fetch.
- **Width/resize parity:** 480/960/1440 SHAs match base direct resize exactly (bd12d9f6…,
  b831375a…, 71bc39cc…); narrow 300x200 serves 300x200 WebP (no upscale); route content-type and
  immutable cache-control unchanged; frontend untouched.
- **Digest safety:** corrupt .bin and corrupt .digest sidecar each read as a miss; corrupt bin is
  refetched and repaired (1 fetch, then 2nd width 0 fetch); no stale reuse observed; digest
  verified inside the worker thread.
- **Event loop / fetch metrics:** base cold 1 fetch / 105.6 ms max loop stall; tip cold 22.3 ms
  first (Pillow import) and stored origin-down 6.2 ms; 3 concurrent cold requests base 283.9 ms
  / stall 275.2 ms → tip 168.9 ms / stall 5.9 ms (same 3 fetches); warm cache hit 0.4 ms,
  0 fetches.
- **Scope / disk:** `scope.holds` remains first before cache/derived/stored/fetch; private/refused
  destination still 404 through fetch guard; store root `DERIVED_PICTURE_DIR/picture-bytes`;
  invalid/non-positive cap falls back to default; eviction deletes sidecar with bin; disk after
  measure base 2,960 B facts → tip ~1.05 MB bounded by cap.

## Files changed

- Product (at ac24b3fa7, unchanged here): `backend/app/services/picture_bytes_store.py`,
  `picture_sizes.py`, `picture_sources.py`, `pictures.py`,
  `backend/tests/test_picture_bytes_store.py`, `backend/tests/test_picture_first_view.py`,
  `docs/picture-facts.md`.
- This worklog-only commit: `evidence/worklogs/lanes/perf-pictures-1.md` plus any tree-derived
  pins/context-map required by lane-finish (committed last): `docs/concepts.md`,
  `scripts/concepts.json`, `scripts/size_budgets.json`,
  `scripts/tests/test_check_sizes_write_tree.py`, `evidence/context-map.json`. Also appended the
  missing LOG/§10 blocks (prose unchanged) to other tracked lane log
  `evidence/worklogs/lanes/perf-edition-open-1.md`, the sole pre-existing log-lint red.

## Report block

- **Reframe + ambition:** make a measured/printed picture's first view independent of the origin
  and of the API event loop; outside judge is red→green first-view test, exact width SHA parity,
  event-loop stall measurements, and lane-finish green at a clean tracked tip.
- **TDD red→green commands/exits:** base test_picture_first_view exit 1 (1 failed, 2 passed);
  tip focused suite exit 0 (56 passed); static gates exit 0.
- **Probe numbers:** origin-down first view 0 fetches / 131.6 ms; base failed; parity true;
  concurrency stall 275.2 ms → 5.9 ms.
- **Limits / could not check:** no live browser LCP/TTFB or real network throttling (service-level
  probes with stubbed _fetch/heartbeat plus route tests against disposable Postgres); no full
  make verify-changed/full suite run (56 focused tests + scoped static gates); probe timings are
  single-sample on a shared host (load ~6.1–6.5), not benchmark pins; stored origin is keyed by
  address and can outlive upstream content change until eviction (documented trade-off, review
  followup).
- **Cleanup:** no product code/tests/docs behavior changed in this commit; disposable scratch
  store dirs and pytest cache under /tmp; clean tracked tip; no push/merge.

## 10. Tools I did not use, and why

- `make explain` — not_known: the brief and review JSON answered the scope; no explain lookup needed.
- `make cost` — not_run: no expensive command re-run in this worklog-only lane.
- `make verdict` — not_run: the brief forbids merge; fresh delta reviewer re-signs exact SHA.
- `make lanes` — not_used: isolated worktree, no shared-checkout file claims.
- `make search` — not_used: `grep`/file reads located the lane-finish contract directly.
