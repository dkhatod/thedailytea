# refresh-decisions-1 — work log

**Wall clock:** 2026-12-17T10:20:00-05:00 → 2026-12-17T12:05:00-05:00 (open)   **Commands:** 41   **Guarded seconds:** unknown
**Tip at start:** 4be8047f5 (+ merge f777722fd @ 63335e4ce)   **Tip at end:** a42cdea15   **Files touched:** 48

## LOG

```jsonl
{"t": "2026-12-17T10:20:00-05:00", "stamp": "observed", "why": "lane start"}
{"t": "~10:25", "stamp": "derived", "cmd": "git coworktree add -b lane/refresh-decisions-1 /tmp/wt-rfd1 origin/land/final5 && git merge --no-ff f777722fd", "exit": 0, "why": "worktree + stack merge; 7 derived conflicts resolved to base then re-derived"}
{"t": null, "stamp": "none", "cmd": "uv run python scripts/rederive.py (merged tree)", "exit": 0, "why": "census 96, reachable 305"}
{"t": null, "stamp": "none", "cmd": "uv run pytest backend/tests/test_fetch_budget.py (new)", "exit": 2, "why": "red: ModuleNotFoundError app.fetch.budget"}
{"t": null, "stamp": "none", "cmd": "uv run pytest test_story_budget.py test_youtube_channel_cache.py test_picture_plan_boundary.py test_manual_press_pool.py", "exit": 1, "why": "red: sequential fetch peak 1, no pending key, page re-read every run, shorts 4, plan over MAX_PICTURES, refreshes_before_compose missing pool_empty, frozen_sources no pending"}
{"t": null, "stamp": "none", "cmd": "make grab-probe GRAB_PROFILE=4eb3993f... (base tree /tmp/wt-rfd1-base, 0..5)", "exit": 0, "why": "base warm walls 12339/18490/13276/6349/4952 ms, p50 12339; stored 260"}
{"t": null, "stamp": "none", "cmd": "grab_stub_probe.py --tree /tmp/wt-rfd1-base then /tmp/wt-rfd1", "exit": 0, "why": "stub differential 14 rows sha256 a32ffd6d both after the plan fix; first two tip runs differed (rows 0, then edgeA6)"}
{"t": null, "stamp": "none", "cmd": "TEST_DATABASE_URL=.../dailytea_rfd1_test uv run pytest test_generate_now_db.py test_manual_press_pool_db.py", "exit": 0, "why": "6 passed after the second-press test moved to ADR-0009 am.01 semantics"}
{"t": null, "stamp": "none", "cmd": "uv run python scripts/check_sizes.py --changed --base 4be8047f5", "exit": 0, "why": "48 changed, 0 over budget"}
{"t": null, "stamp": "none", "cmd": "uv run python scripts/static_delta.py --base 4be8047f5", "exit": 0, "why": "PASS after pyrefly/format fixes"}
{"t": null, "stamp": "none", "cmd": "uv run harness/bin/harness.py check --fail-on-seam --base 4be8047f5", "exit": 0, "why": "plugins + schema seam checks ran and passed"}
{"t": null, "stamp": "none", "cmd": "make verify-changed BASE=4be8047f5", "exit": 2, "why": "fell back to whole suite (plugins opened by path, 232 files, 604 s) and ran verify-fast — forbidden in a lane; suite red was derived-pins stale (census/concepts/report), since fixed; recorded as the fallback cost"}
{"t": null, "stamp": "none", "cmd": "uv run pytest scripts/tests/test_projection_census.py (after doc requote)", "exit": 0, "why": "10 passed"}
```

## 1. Where I started, and why there

The brief named the stack tip `f777722fd` as the base of this work. I merged it first; the
derived conflicts (docs/concepts.md, projection-layer-design.md, census.json, report.*,
tip_stamps.json, STATE.md) were resolved to base and re-derived at the merged tree (census 96,
reachable 305). Then I wrote red tests for all five behaviour changes before any production
edit, and ran them: every one failed for the expected reason (import missing; peak in flight 1;
`capped` without a queue; channel page re-fetched; shorts peak 4; `MAX_CONCURRENT == 4`;
`refreshes_before_compose` missing `pool_empty`; `frozen_sources` had no `pending`).

The brief's premise that the 20 s deadline "never hit" held in the previous study; the owner's
mid-lane correction made the deadline a deferral anyway (no silent `cancelled`), and the
grab-completeness-scout study settled the lossless shapes I adopted.

## 2. The recon that paid, and the recon that did not

- **Paid:** reading `grab-completeness-scout` §9's cap table; it named the exact losses
  (`refresh_wait` cancel, `FETCH_PER_RUN` without a frontier, `owed_rows` reading only
  `payload["image"]`, `_planned_reads` past the fill limit) and saved a re-derivation.
- **Paid:** the stub differential twice. It caught two things unit tests did not: a bound
  `build_client` import in the new `worker_refresh` (stub replaced `app.fetch.build_client`
  but the module had its own reference → 0 rows), and a plan that differed from a sequential
  pass on the edge feed (repeated lead/body URL + a 404 read).
- **Paid:** running the real compose on both trees for the same cloned pool (same edition).
- **Did not pay:** `make verify-changed BASE=4be8047f5` — plugin files opened by path made it
  fall back to the whole suite (604 s) and run verify-fast, which a lane must never run; I
  recorded that and used owning tests + static + seam instead. It also ran concurrently with
  the first tip probe, so that probe was discarded as contended.

## 3. Decisions, and what decided them

- **Host budget in the fetch layer, deferral as a 429 return flag** (`app/fetch/budget.py`),
  because the plugin boundary forbids plugins importing domain layers and `ctx.http` is the
  one door; a deferred request gets `429` + `Retry-After` + `X-Tea-Host-Budget: deferred`,
  the same shape as a real 429 so the plugin's queue handles both.
- **Pending frontier in `ctx.state["pending"]` with a retention window** from the feed's own
  published span (+ one cadence, clamped 1 h–30 d), and `source_state.next_fetch_at` (an
  unused column since migration 0001) as the persisted next attempt: no migration needed.
- **`HOST_CONCURRENCY = 8` and `HOST_BURST = 8`**: at 4, the tip probe showed guardian's 46
  header reads sitting behind the 4-slot host cap, so `MAX_CONCURRENT = 8` was silently
  throttled to 4 on a single picture host.
- **No new dependency** (owner ruling): hishel measured ≤0.16 s on 1 of 16 sources (< 0.3 s
  gate); the hand-rolled token bucket ran the story fan-out with identical stored bytes;
  trafilatura is already the extractor.
- **Manual press (ADR-0009 am. 01):** refresh before compose iff `pool_empty or first_edition`;
  a non-empty pool composes as it stands and queues a background `ingest` job (dedupe slot
  `"manual"`, trigger manual, `fresh_since=None`). The probe now drains that job in one issue
  and records `reader_wait_ms` separately.

## 4. Dead ends, with their price

- **First stub differential tip run stored 0 rows** (~3 min to diagnose): `worker_refresh`
  imported `build_client` at module load, so the probe's patch of `app.fetch.build_client`
  was bypassed. Fix: import inside `_fetch_client`. Regression test added.
- **Second tip stub run differed on edgeA6** (~10 min): `_planned_reads` duplicated the lead
  image URL in the body slot and simulated fills per slot; a 404 read did not promote the
  next picture. Fix: dedupe URLs in the plan, track seen, and `HeaderBudget._promote` frees a
  fill slot on a `None` answer. The stub is byte-identical again.
- **First tip probe (contended and pre-drain):** warm issues 1/3/4 measured ~10 ms because
  the probe did not run the queued `ingest` job; fixed in the probe to drain it and record
  reader wait. Discarded that run and re-ran clean.

## 5. What I could not find

- No reader-visible owed count already existed; the only stored place a pending story could be
  named was the item payload (`payload.story.state == "capped"`) and `source_state`, so the
  edition's `frozen_sources.alias.pending`/`owed_pictures` is derived from the pool at compose
  time. No measurement of the background ingest's latency when the worker is busy (one tick).
- No existing generator for `docs/projection-layer-design.md`: census values re-quoted by hand
  (universe 96, 88 orphans, 38 different, explain catalogue 48/112/35/3/74, tip-audit
  84/26/3/13/42, explain map 19 873 B) and the `scripts/probes/grab_probe.py` orphan row added
  to §3.

## 6. Where I waited

- Live network variance: a picture host's reads ranged 40–580 ms; guardian's 46 reads took
  2.5–10.9 s across issues; youtube's 16 requests took 3.4–4.1 s in the contended run.
- `make verify-changed` fallback ran the whole suite (604 s) while a tip probe was running;
  both that probe and the wall are reported with that context.

## 7. What I would delete, and what I would keep

- **Keep** the fetch layer's 429 return flag and `HeaderBudget._promote`; **delete** the
  unused `settle_after_s` path eventually (kept because a test pins the first-edition grace
  argument; deadline deferral supersedes it in practice).
- I believe in deleting the plugin's `FETCH_DELAY_S` (done) and, next, `stories` capped
  eviction as a silent path (now backed by `pending`).

## 8. What I would tell the next lane, in three lines

1. The fetch-layer host cap also bounds picture-header reads: at `HOST_CONCURRENCY = 4` a
   single picture host throttled `MAX_CONCURRENT = 8`; both are 8 now.
2. `make grab-probe` drains the background ingest job in one issue and records
   `reader_wait_ms` and `wall_ms`; run it alone (no suite in parallel) or the network variance
   owns the numbers.
3. Run `rederive.py` after the worklog/STATE commit, then `make concepts ARGS=--write`; the
   census counts live in `docs/projection-layer-design.md` and the concepts ledger.

## 9. Honest numbers

- Stored items identical base vs tip on the stub differential: 14 rows, sha256 `a32ffd6d…`
  both (evidenced: `records/studies/data/source-grab-decisions-2026-12-17/stub_*`).
- Tip warm reader wait p50 11.6 ms (8.9–28.1); full grab wall p50 3 661.1 ms vs base 12 338.8 ms
  (3.37×), honest floor p50 3 350.4 ms (2 348–4 028) — evidenced: `tip/results.jsonl` and
  `base/results.jsonl`; study `source-grab-decisions-2026-12-17.md`.
- Stub differential wall 2 166.7 → 271.6 ms with byte-identical rows (8× on the stub; no pacing sleep).
- Fixing the `build_client` binding saved a failed stub run (~3 min, evidenced by re-run).
- Not measured: background ingest tick latency on a busy worker (unevidenced).

## 10. Tools I did not use, and why (an enum)

`make find` — not_known before first grep (I grepped). `make explain` — not_known.
`make cost` — not_known. `make verdict` — not_known (used `static_delta --base`).
`make reds` — not_needed. `make lanes` — not_known. `make verify-changed` — wrong_shape
(fell back to the whole suite for plugin paths).
