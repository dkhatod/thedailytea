# refresh-10x-1 — work log

**Wall clock:** 2026-12-17T04:11:53-05:00 → (open)   **Commands:** 1   **Guarded seconds:** unknown
**Tip at start:** b6d705678   **Tip at end:** b6d705678   **Files touched:** 0

## LOG

```jsonl
{"t": "2026-12-17T04:11:53-05:00", "stamp": "observed", "why": "lane start"}
{"t": null, "stamp": "none", "cmd": "git coworktree add -b lane/refresh-10x-1 /tmp/wt-rf1 origin/land/final5", "exit": 0, "why": "worktree from 90565a148; coworktree so .env and plugins come along"}
{"t": null, "stamp": "none", "cmd": "createdb -O dailytea dailytea_rf1_1217 && migrate.py && seed.py (profile 8eb9da88, 16 sources)", "exit": 0, "why": "scratch DB seeded from the dev pool, dev DB read-only"}
{"t": null, "stamp": "none", "cmd": "uv run python scripts/probes/grab_probe.py --issue 0..5 (base, 5 warm + 1 cold)", "exit": 0, "why": "base measurement: wall p50 12 373 ms, fill 2 013 ms p50, stalls 1 345 ms p50, floor 3 909 ms"}
{"t": null, "stamp": "none", "cmd": "uv run pytest backend/tests/test_picture_sizes.py -k concurrency_together", "exit": 1, "why": "red first: fill_changed peak in flight 1, not 4"}
{"t": null, "stamp": "none", "cmd": "uv run pytest backend/tests/test_plugin_rss.py -k stall", "exit": 1, "why": "red first: 201 ms event-loop stall while a 1 MB feed parsed"}
{"t": null, "stamp": "none", "cmd": "uv run pytest backend/tests/test_ingest_contract.py -k 'unchanged_plugin_state or nested_change'", "exit": 1, "why": "red first: state written back unchanged; then the shallow-copy bug the tip run exposed"}
{"t": null, "stamp": "none", "cmd": "uv run python scripts/probes/grab_probe.py --issue 0..5 (tip)", "exit": 0, "why": "tip measurement: wall p50 10 479 ms; stalls 0 ms; fill 1 130 ms"}
{"t": null, "stamp": "none", "cmd": "diff stub_base/items.txt stub_tip/items.txt (grab_stub_probe.py, 4 stub sources, base tree vs tip tree)", "exit": 0, "why": "identical stored items: 14 rows, sha256 a32ffd6d… both"}
{"t": null, "stamp": "none", "cmd": "uv run python scripts/rederive.py", "exit": 0, "why": "census class added for the probe; reachable live 303 -> 304"}
```

## 1. Where I started, and why there

The brief named `records/studies/build-time-measure-2026-12-16.md` (refresh p50 15.87 s, 16-source pool) and said
"measure first". I read the module docstrings the brief named and then built `scripts/probes/grab_probe.py` before
touching any code: one manual press through `work_tick → _run_compose → _refresh → run_ingest`, compose stubbed,
telemetry on, wrappers per stage plus an event-loop stall watcher. The first cold run already showed the shape of
the answer: the tail source was spending 7.7–9.3 s in `store.fill_changed` and 9.4 s in `fetch.plugin`, while every
curl of the same origins answered in 0.14–0.76 s.

## 2. The recon that paid, and the recon that did not

- **Paid**: running the probe before reading `fullstory.py`. The 9–10 s in `fetch.plugin` did not come from an origin;
  it was `FETCH_DELAY_S = 1.0` between ten sequential story fetches. One `curl -w` loop over the 14 distinct source
  URLs (0.17–0.76 s each) proved the origins were not the problem in 30 s.
- **Paid**: the stall watcher. Without it, `db.save_state` looked like 300–700 ms on three sources; in isolation the
  same write is 17–37 ms. The missing 0.3–0.7 s was six substack feeds' `parse_feed` (50–290 ms each) blocking the
  one event loop. The fix (threads) cut 1.3 s/run and was not on the candidate list.
- **Did not pay**: the ecosystem-scout's conditional-GET steer as a wall lever. `curl -sSI` + `If-None-Match` on the
  pool: guardian 304s (115 vs 278 ms), substack ETags are per-request nonces (200, same bytes), bbc has no ETag,
  youtube/google-news are `no-store`. ≤0.16 s on 1 of 16 sources — measured, deferred with numbers.

## 3. Decisions, and what decided them

- **Fix the concurrency bug rather than defer the header reads.** The brief's lever (a) was "header reads off the
  ingest path"; deferring changes the stored payload of the version being inserted (item_versions is append-only), which
  breaks the brief's own identical-items bar. The measured fact (peak in flight 1 of a budget designed for 4) gave a
  payload-identical cut instead.
- **Make the allowance order-preserving.** Concurrency spent the 64-read ceiling in network-arrival order. A back-to-back
  live pair showed 30 of 196 stored payloads differing; pinning the budget to a row-ordered plan of addresses brought
  that to 26 (all upstream: youtube counters, form-probe flips) and made the stub differential byte-identical, including
  a feed whose pictures 404.
- **Did not touch ADR-0091 rule 4** (sequential 1.0 s story pacing): accepted owner ADR, gated tier, and it is 88 % of
  the remaining wall. Named as the owner decision with the measured origin time (2.0–5.2 s sum) and the projection.
- **Did not change the manual press to compose from the pool as it stands** (ADR-0009; the 2026-12-02 revert is in
  `refreshes_before_compose`'s docstring). Named the semantics and the projection instead.

## 4. Dead ends, with their price

- Two base runs were needed because the first probe had no loop-stall watcher: ~2.5 min re-run, worth it.
- My first plugin-state skip compared against a shallow copy: it silently dropped nested `stories[id]` writes and made
  bbc/guardian refetch 10 stories every run (found in the tip measurement: `new=0` yet 10 story pages fetched at 1.0 s
  spacing). Cost: one extra tip run (~2 min) and a deep-copy fix + red-first test. Lesson: `dict(x)` is not a snapshot
  of a nested JSON state.
- First stub run had `/pic/N` 404s because the picture feed's short bodies also count as excerpts (fullstory fetched
  them); set `fetch_full_story: false` on that source.

## 5. What I could not find

- No ADR or doc that names a number for politeness (the code says "provisional and all measured nowhere yet") and no
  owner ruling on `FETCH_DELAY_S`. The 1.0 s is the ADR's.
- No measurement of compose on this scratch DB (compose stubbed on purpose; the build-time study owns it).

## 6. Where I waited

- Live network variance on the picture hosts (±2× per range read run to run) and google_news rate-limiting the tip
  pair (`rate_limited` 429). The stub differential was added so the identical-items proof does not depend on the
  weather.

## 7. What I would delete, and what I would keep

- **Keep** `HeaderBudget`'s ceiling and dedupe — they are the reason a 45-item feed is 64 reads and not 200, and the
  plan in `fill_changed` now makes that ceiling order-stable. **Delete** nothing in these modules this lane: the dead
  paths I looked for (`_fetch_one` single-source path, `settle_after_s`) are live or owned by another lane's tests.
- I believe in the deletion of `FETCH_DELAY_S` as a plugin-level constant once the fetch layer owns per-host limits
  (ADR-0091 says they belong there); not this lane's call.

## 8. What I would tell the next lane, in three lines

1. Measure the tail source's *stages* first; the origin is rarely the wall here — our own pacing sleep and sequential
   reads are.
2. Never compare a concurrent read set to a sequential one without pinning the allowance; the cap boundary is where
   payloads silently diverge.
3. `make grab-probe GRAB_PROFILE=<uuid> GRAB_OUT=/tmp/x ARGS="--issue 1"` on a seeded scratch DB reproduces every
   number in the study; `data/source-grab-10x-2026-12-17/analyze.py` recomputes the tables from `results.jsonl`.
