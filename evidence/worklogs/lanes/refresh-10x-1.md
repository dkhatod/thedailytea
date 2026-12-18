# refresh-10x-1 — work log

**Wall clock:** 2026-12-17T04:11:53-05:00 → (open)   **Commands:** 1   **Guarded seconds:** unknown
**Tip at start:** b6d705678   **Tip at end:** b6d705678   **Files touched:** 0

## LOG

```jsonl
{"t": "2026-12-17T04:11:53-05:00", "stamp": "observed", "why": "lane start"}
{"t": null, "stamp": "none", "cmd": "git coworktree add -b lane/refresh-10x-1 /tmp/wt-rf1 origin/land/final5", "exit": 0, "why": "worktree from 90565a148"}
{"t": null, "stamp": "none", "cmd": "createdb dailytea_rf1_1217 && migrate.py && seed.py (profile 8eb9da88, 16 sources)", "exit": 0, "why": "scratch DB seeded from the dev pool"}
{"t": null, "stamp": "none", "cmd": "uv run python scripts/probes/grab_probe.py --issue 0..5 (base)", "exit": 0, "why": "base: wall p50 12 373 ms, fill 2 013, stalls 1 345, floor 3 909"}
{"t": null, "stamp": "none", "cmd": "uv run pytest backend/tests/test_picture_header_reads.py backend/tests/test_plugin_parse_offload.py", "exit": 1, "why": "red first: peak in flight 1 of 4; 100+ ms loop stall during a heavy Substack parse"}
{"t": null, "stamp": "none", "cmd": "uv run python scripts/probes/grab_probe.py --issue 0..5 (tip, final commit)", "exit": 0, "why": "tip: wall p50 10 323 ms, stalls 57 ms p50, fill 1 060 ms"}
{"t": null, "stamp": "none", "cmd": "grab_stub_probe.py on /tmp/wt-rf1-base and /tmp/wt-rf1; diff items.txt", "exit": 0, "why": "identical stored items: 14 rows, sha256 a32ffd6d both"}
{"t": null, "stamp": "none", "cmd": "make verify-changed BASE=90565a148", "exit": 2, "why": "fell back to the whole suite (plugin files opened by path); static green, suite red from pins the lane had to re-derive"}
{"t": null, "stamp": "none", "cmd": "make verify-static-changed BASE=90565a148; check_sizes --changed --base; harness.py check --fail-on-seam --base", "exit": 0, "why": "static green for 19 files; 0 over budget; plugins seam check passed (gated review noted)"}
{"t": null, "stamp": "none", "cmd": "uv run python scripts/rederive.py (clean tree)", "exit": 0, "why": "census 96, reachable live 304, report, stamps: sabotage 47/47, param 17/17, scenarios 49, parity green"}
{"t": null, "stamp": "none", "cmd": "make tip-audit ARGS=--require-tip", "exit": 1, "why": "69/70: the one red is the suite receipt (lander's), four walls read and green"}
```


## 1. Where I started, and why there

The brief named the build-time study (refresh p50 15.87 s on the 16-source pool) and said measure first. I built
`scripts/probes/grab_probe.py` before touching code: one manual "Generate now" through `work_tick → _run_compose →
_refresh → run_ingest`, compose stubbed, telemetry on, per-stage wrappers and a loop-stall watcher. The first cold
run gave the shape of the answer: the tail source spent 7.7–9.3 s in `store.fill_changed` and 9.4 s in
`fetch.plugin`, while `curl` of the same origins answered in 0.14–0.76 s.

## 2. The recon that paid, and the recon that did not

- **Paid**: one `curl -w` loop over the 14 distinct source URLs (0.17–0.76 s) — it took 30 s to prove the origins
  were not the wall. `fetch.plugin`'s 9.4 s was `FETCH_DELAY_S = 1.0` between ten sequential story fetches.
- **Paid**: the stall watcher. Without it `db.save_state` looked like 0.3–0.7 s on three sources; in isolation the
  same write is 17–37 ms. The missing time was `parse_feed` blocking the loop: six Substack feeds (50–290 ms each)
  and NPR's RSS feed (10 full-text entries, **106.5 ms** — found only after the first split left a 195–360 ms stall;
  the guardian/bbc feeds I sampled first are 0.6–2.7 ms). The fix (worker threads) cut 1.3 s/run and was not on the
  brief's candidate list.
- **Did not pay**: conditional GET as a wall lever. `curl -sSI` + `If-None-Match`: guardian 304s (115 vs 278 ms),
  substack ETags are per-request nonces (200, same bytes), bbc has no ETag, youtube/google-news `no-store`.
  ≤0.16 s on 1 of 16 sources — measured, deferred with numbers.

## 3. Decisions, and what decided them

- **Fix the concurrency bug instead of deferring header reads.** Deferral changes the stored payload of the version
  being inserted (item_versions is append-only), breaking the brief's identical-items bar. The measured fact (peak 1
  in flight of a budget designed for 4) gave a payload-identical cut instead.
- **Pin the allowance to the row order.** Concurrency spent the 64-read ceiling in arrival order: a back-to-back
  live pair showed 30 of 196 payloads differing. `HeaderBudget.reserve` + `_planned_reads` brought it to 26 (all
  upstream) and made the stub differential byte-identical, including a feed whose pictures 404.
- **Plugins use the stdlib, not a new SDK module.** I first wrote `app/plugins/offload.py`; `harness.toml` says a
  change under `app/plugins/` is gated and an SDK change needs an ADR. `asyncio.to_thread` is stdlib and the plugin
  boundary note allows it: no plugin-visible API changed, so no ADR. `story_text.py` is internal to fullstory and
  no plugin imports it.
- **rss re-exports narrowed**: threading rss's parse needed 3 lines and the file sat at its 60-line budget;
  `article_blocks`/`html_to_blocks` moved off the plugin module's imports (they live in `feedparse`, which is what
  `test_rss_body.py` actually imports) and `__all__` became `["fetch", "parse_feed"]` (the two names its tests use).
- **Did not touch ADR-0091 rule 4** (sequential 1.0 s story pacing): accepted owner ADR, 88 % of the remaining wall.
  **Did not change the manual press to compose from the pool** (ADR-0009; the 2026-12-02 revert is in
  `refreshes_before_compose`'s docstring). Both named with projections in the study.
- **Dropped the plugin-state write skip.** After the parse fix the write is 6–24 ms/run, and its first version
  compared a shallow copy — it silently dropped nested `stories[id]` edits and made bbc/guardian refetch ten
  stories every run (found in the tip measurement: `new=0` yet ten story pages fetched at 1.0 s spacing). Not worth
  a split for 20 ms; the lesson (a dict() is not a snapshot of nested JSON) is in the study.

## 4. Dead ends, with their price

- The state-skip bug cost one extra tip run (~2 min) and is described above.
- First stub run had `/pic/N` 404s: the picture feed's short bodies also count as excerpts (fullstory fetched them);
  `fetch_full_story: false` on that source.
- **The size wall.** Every touched file's budget equals its base line count, so every added line needs a split:
  `picture_headers.py` out of `picture_sizes.py`, `story_text.py` out of `fullstory.py`, `substack/archive.py` out
  of the substack plugin (the host loader already treats a plugin `__init__.py` as a package, so relative imports
  work), `census_classes.py` out of `census.py`, three new test files. ~2 h of the lane went into those splits and
  the pins they moved (census counts, the projection doc's quoted numbers, concepts ledger, report, wall stamps),
  not into the perf work. Name it as friction: four **friction**-shaped candidates — a new `[registered]` row shifts
  `selftest.toml` line numbers a doc test pins (append at the end), a doc quoting census counts must be re-quoted by
  hand, `test_projection_census.py` sat exactly at 700 lines, and the owner non-gate table is full.

## 5. What I could not find

- No ADR or doc names a number for story politeness (the code says "provisional and all measured nowhere yet") and
  no owner ruling on `FETCH_DELAY_S`; the 1.0 s is ADR-0091 rule 4's.
- No measurement of compose on this scratch DB (compose stubbed on purpose; the build-time study owns it).

## 6. Where I waited

- Live network variance on picture hosts (a range read 40–580 ms run to run) and google_news rate-limiting a pair
  run (429 `rate_limited`, recorded on the source). The stub differential was added so the identity proof does not
  depend on the weather.
- The `verify-changed` fallback: because plugin modules are "opened by path", `verify-changed` could not attribute
  and ran the whole suite (11 min) — which lanes are told never to run. It was the tool's fallback, not a choice;
  the lane's own checks were `verify-static-changed`, `check_sizes --changed --base`, the seam gate, `rederive`,
  `tip-audit --require-tip` (69/70) and the owning tests.

## 7. What I would delete, and what I would keep

- **Keep** `HeaderBudget`'s ceiling and dedupe; the plan now makes the ceiling order-stable. **Delete** nothing in
  these modules in this lane: `_fetch_one` and `settle_after_s` are live or owned by another lane's tests.
- I believe in deleting `FETCH_DELAY_S` as a plugin constant once the fetch layer owns per-host limits (ADR-0091
  says they belong there); not this lane's call.

## 8. What I would tell the next lane, in three lines

1. Measure the tail source's *stages* first; the origin is rarely the wall here — our own pacing sleep and
   sequential reads are.
2. Never compare a concurrent read set to a sequential one without pinning the allowance; the cap boundary is where
   payloads silently diverge. And `dict(x)` is not a snapshot of a nested JSON state.
3. `make grab-probe GRAB_PROFILE=<uuid> GRAB_OUT=/tmp/x ARGS="--issue 1"` reproduces every number; `analyze.py`
   recomputes the tables from `results.jsonl`; the stub differential is the fixed-input identical-items proof.

## 10. Tools I did not use, and why

**Recorded after the fact from this log's own commands.** A verb the log never mentions is
marked unknown: the log cannot tell whether that verb was unneeded or simply unrecorded.

- `make find` — `not_known`: this row was derived from the log's own commands after the lane closed
- `make explain` — `not_known`: this row was derived from the log's own commands after the lane closed
- `make cost` — `not_known`: this row was derived from the log's own commands after the lane closed
- `make verdict` — `not_known`: this row was derived from the log's own commands after the lane closed
- `make lanes` — `not_known`: this row was derived from the log's own commands after the lane closed
