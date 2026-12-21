# page-png-picture-fetch-1 — work log

**Wall clock:** 2026-12-19T17:20:48-05:00 → 2026-12-19T17:45:00-05:00 (~25 min)   **Commands:** 28   **Guarded seconds:** unknown
**Tip at start:** 746ebe584   **Tip at end:** 6c8fcb370ece7688b5478449f5095571f9a9524e   **Files touched:** 15 tracked

## LOG

```jsonl
{"t": "2026-12-19T17:20:48-05:00", "stamp": "observed", "why": "lane start"}
{"t": null, "stamp": "none", "cmd": "git coworktree add -b lane/page-png-picture-fetch-1 /tmp/wt-pic1 origin/land/final5", "exit": 0, "why": "worktree"}
{"t": null, "stamp": "none", "cmd": "uv run pytest scripts/edition_reel/tests/test_picture_fetch.py -q -m 'not slow'", "exit": 1, "why": "red tests before picture_fetch existed"}
{"t": null, "stamp": "none", "cmd": "uv run pytest scripts/edition_reel/tests/test_picture_fetch.py -q", "exit": 0, "why": "fetch + CLI + slow real-reader shot green"}
{"t": null, "stamp": "none", "cmd": "uv run python scripts/page_png.py --day watching-2026-11-15 --frames phone --pages 1 --allow-missing-pictures --out /tmp/pic1-before", "exit": 0, "why": "baseline missing placeholder 0/1 broken 1, 5 uncached"}
{"t": null, "stamp": "none", "cmd": "uv run python scripts/page_png.py --day watching-2026-11-15 --frames phone --fetch-pictures --out /tmp/pic1-watch-all", "exit": 0, "why": "real fetch: 7 fetched, 0 unavailable, all pages drawn"}
{"t": null, "stamp": "none", "cmd": "uv run python scripts/page_png.py --day fullstory-2026-11-16 --frames phone --fetch-pictures --out /tmp/pic1-fullstory-phone", "exit": 0, "why": "real fetch: 12 fetched, 0 unavailable, all pages drawn"}
{"t": null, "stamp": "none", "cmd": "mutation: make fetch_missing skip pending, run test_picture_fetch.py -m 'not slow', then git checkout -- picture_fetch.py", "exit": 1, "why": "5 tests failed when fetch-on-miss reverted; restored green"}
{"t": null, "stamp": "none", "cmd": "make verify-static-changed BASE=746ebe584", "exit": 0, "why": "scoped static green after context-map write"}
{"t": null, "stamp": "none", "cmd": "make verify-static-delta BASE=746ebe584", "exit": 0, "why": "static_delta PASS new 0 pre-existing 0"}
{"t": null, "stamp": "none", "cmd": "uv run harness/bin/harness.py check --fail-on-seam --base 746ebe584", "exit": 0, "why": "seam 0"}
{"t": null, "stamp": "none", "cmd": "uv run python scripts/check_sizes.py --changed --base 746ebe584", "exit": 0, "why": "sizes 0 over, page_png 425/425"}
{"t": null, "stamp": "none", "cmd": "uv run python scripts/check_comments.py --changed 746ebe584", "exit": 0, "why": "0 unmarked comments added"}
```

## 1. Where I started, and why there

Read the brief, `page_png.py`, `compose_days.py`, `page.mjs`, `pictures.mjs`, `served.py`, `warm.mjs`, and the base ADR-0121 amendment 01. Created the worktree at `origin/land/final5` 746ebe584 and ran `make lane-start`. The brief's diagnosis was right in the result but incomplete in the cause: `page_png.py` was passing `picture_cache` into `cached_compose`, which added a second compose with `cannot_serve`; on a cold cache that silently produced a different paper without the picture. The cache itself held 33 files for `day-2026-12-02` only; missing days were never warmed. The relative row was: `page_png` did not fetch, and its cache-miss path erased the picture before the reader could show a placeholder.

## 2. The recon that paid, and the recon that did not

- Paid: reading `page_png.py` + `compose_days.py` line 149-193 showed `unserved()` second compose. The reviewed base 746ebe584 with its original `picture_cache` withholding gave watching phone page 1 `pictures 0/1 drawn broken 1`, 3 uncached requests and a 6-picture-primitive plan; the 5-uncached / 8-primitive figure was the post-withholding-removal working tree, not base. Both plans and the code path verify the real visual evidence defect.
- Paid: cache listing (`harness-local/cache/edition-reel-pictures`): 33 files, manifest says `day-2026-12-02`; not stale bytes, just missing days/URLs.
- Paid: `grep` showed `warm.mjs` is an explicit network prewarm with 15 s / 600 items / 600 s ceilings, hashes only; `page_png` never called it and `warm` composes with the same picture cache so could not fill missing before the second pass.
- Did not pay: initial idea to add fetch-on-miss to `pictures.mjs` alone; compose runs before the browser and would already have removed the picture. The fetch has to happen between plan read and shoot, and `page_png` must not ask `cached_compose` to withhold.

## 3. Decisions, and what decided them

- Explicit `--fetch-pictures` flag, offline default unchanged. Offline determinism and existing offline tests stay; the visual comparison lane passes the flag. Reversible: remove the flag or flip default.
- Python `picture_fetch.py` module with bounded GET, content-type allow-list, 32 MiB cap, loopback/credential/path-traversal refusal, atomic temp+`os.replace`, cache reuse by sha256, concurrency 4, distinct failure cause per unique URL. Rejected: calling `warm.mjs` because it has no content-type/size/loopback/traversal checks and writes synchronously; rejected: reusing product proxy because no product code changes allowed.
- `page_png` now calls `cached_compose` without `picture_cache`. A missing or failed URL remains in the plan, draws the stated plate, counts as `broken` and fails unless `--allow-missing-pictures`. This keeps ADR-0121 am.01's composer behavior for other callers while fixing this renderer's evidence fidelity.
- `pictures.mjs` serves a cached loopback URL too (only the local stub test needs a loopback plan address; production fetch refuses loopback); `page.mjs` `settle` now awaits `img.decode()` for complete images and decodes background probes, treating naturalWidth 0 / rejected decode as definitive failure.

## 4. Dead ends, with their price

- First slow stub plan passed only `{"pages": lead["pages"]}` to the dev route: HTTP 500; cost ~3 s. Fixed by passing the full fixture plan.
- Tried to place path-traversal validation after loopback check: test showed loopback won the cause; moved traversal before loopback (~1 min).
- Tried relying on `page.mjs` existing `image.complete`: the failed loopback request still left `broken 1`, `missingFrames 0`; proved the screenshot path needed cache serving and decode wait.
- `timeout` command absent (`command -v timeout` -> no-timeout); bounded via pytest/node timeouts and shell timeoutMs.

## 5. What I could not find

No live dead/404 image URL was exercised in the real corpus attempt: both watching-2026-11-15 phone (7 URLs) and fullstory-2026-11-16 phone (12 URLs) fetched cleanly with unavailable 0. The 404/403/timeout/HTML/oversize/empty and safety refusals are proved only by the local stub tests. A future instrument should have a real dead-link probe day or record fetched failure causes in the lake; today only stdout/stub tests carry that.

## 6. Where I waited

Real fullstory compose + 37 phone page shots took 26.1 s; watching all phone pages 5.9 s; cold compose in `page_png` baseline 3.6 s. No other waits >= 30 s.

## 7. What I would delete, and what I would keep

Delete: the `picture_cache` argument path from `page_png` entirely (done in this change: it was the silent elimination). Keep: `warm.mjs` as the explicit all-days prewarm and `served.py` for other tools; `page_png --fetch-pictures` is the bounded per-day fallback.

## 8. What I would tell the next lane, in three lines

1. For visual fidelity use `uv run python scripts/page_png.py --day <day> --frames <frame> --fetch-pictures`; offline cache-miss now fails instead of composing a picture-less paper.
2. The cache is sha256(URL).ext; existing files are never refetched, and failures are `<name> <hash16> <cause>` (http-404/http-403/timeout/content-type/too-large/empty/loopback/traversal/credentials).
3. Do not pass `picture_cache` back to `page_png`'s `cached_compose`; that re-enables the second paper with pictures withheld.

## 9. Honest numbers

- Real cache additions: watching +7 files (3,151,792 -> 3,576,436 bytes total before fullstory), 0 unavailable; fullstory +12 files (3,576,436 -> 9,560,135 bytes), 0 unavailable. `evidenced` by the commands above and cache byte counts.
- Baseline vs fetch: watching phone page 1 0/1 drawn broken 1 -> 1/1 drawn broken 0; all pages 0 broken. `evidenced` by stdout of `/tmp/pic1-before` vs `/tmp/pic1-watch-all`.
- Mutation: fetch-on-miss disabled -> 5 of 7 fast tests failed; restored -> 7 passed. `evidenced` by terminal output in this lane.
- Time cost estimate: fetch adds ~0.3-2 s per missing URL on network; not measured as a controlled benchmark. `unevidenced`.

## 10. Tools I did not use, and why

- make find — `not_known` (no prior path index recall; used grep/read).
- make explain — `not_used` (no gate explained; read source directly).
- make cost — `not_run` (no long suite started; no wide gate).
- make verdict — `not_run` (no merge/push; final checks run directly).
- make lanes — `not_used` (single worktree lane, no shared-file claim needed).

## 11. Ambitious frame and reframe (honest)

**Goal beyond the goal:** visual comparison is an evidence-rendering instrument, not a screenshot generator; a pixel diff between a real reader image and a cache-miss plate measures the harness, not the paper. Altitude rung reached: 2 of 3 (made this instrument faithful: fetch missing plan URLs before compose/shoot, decode barrier, distinct unavailable causes); rung 3 (a product/runtime fetch-on-miss or a shared evidence cache policy for every rehearsal tool) is not built because product code is out of scope and other callers (`reel`, `engine_ab`) still use their own prewarm/withhold paths. Depth: raw evidence started from the 33-file cache manifest and actual plan URLs, not the brief's summary; outside judges are the local HTTP stub, the slow real SvelteKit screenshot whose red pixel proves a real image (not a plate), and the mutation run where reverting fetch turns tests red. Range: borrowed from archival replay/record-replay (deterministic cache hit must be explicit and reusable), web rendering performance (decode barrier vs load event), and observability (distinct causes beat a generic placeholder count). Reframe in the worklog: the problem is **evidence-rendering fidelity** — a rehearsal must not substitute a cache-miss artifact for the reader's material, and must say which missing data it could not fetch. Honest limits: no live unavailable URL was observed; no product/runtime fix; default is opt-in fetch, so a lane that forgets `--fetch-pictures` still sees explicit failure rather than silent elimination.
