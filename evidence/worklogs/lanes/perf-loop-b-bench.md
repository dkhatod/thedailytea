# perf-loop-b-bench — worklog

**Where I started.** `lane/perf-loop-b-bench` off `origin/land/final5` = `c7178e1f5`; worktree
`/tmp/wt-plb`. Read `docs/harness/HEAD.md`, the perf-loop design §1(b) whole, the prune/build-time
studies and their probes (`probe_prune.py`, `probe_btm.py`, `seed.py`), then the tree's seams:
`scripts/probes/engine_ab.py`, `Makefile` (`explain`, `tip-audit`, `rederive`), `census.py`,
`explain_non_gates.py`, `harness/selftest.toml`, `worker.py::work_tick`, `telemetry.py`.

**Recon that paid.** The studies' worker path (`enqueue(kind="compose", trigger="schedule")` →
`work_tick` → `ComposeService.compose`, then `PerformanceRecorder.close()` and read spans from the
duckdb file by `sha256(worker_id)[:16].duckdb`) is the whole runner; `edition_items` hash and
`page_hash` come from the same queries as `probe_prune`. Dev DB facts: profile `8eb9da88` has 16
sources, 726 items for its user, 883 item_versions, payload text 6.4 MB, newest `fetched_at`
2026-12-11 01:45 EST; it predates `item_versions.revision` and `profiles.composer`, and
`profiles.layout_schema`/`schedule_schema` are generated columns in this tree's schema (all three
failed on the first freeze/seed attempt, 2 minutes). `rederive` runs the pin cycle: census.json,
`EXPECTED`, `reachable_pins.json`, report page, tip stamps.

**Recon that did not pay.** Hunting for `event` items in the pool (none — the `is_current` filter
never fires for this profile; every timestamp shift in the reports is calendar/age based). Comparing
the studies' 279 vs 199 pool counts (different live fetches, not a filter).

**Dead ends, with price.**
1. **Re-dating by `run_now - snapshot_at` (the design's literal words) flaps.** Two runs 15 minutes
   apart with the same frozen pool, same tree: every `page_plan` digest differed and issue 1's
   `edition_items` hash differed (60 s × 2 + debug pair ≈ 5 min). Cause: the shift moves timestamps
   across local-midnight boundaries (`age_days` is date-based) and `goodbye_words`/`next_slot` reads
   time-of-day and weekday. Fix: pin the worker tick's `now` (`worker.py:220` `now = now or
   datetime.now(UTC)`) to the pool's `snapshot_at` (its newest `fetched_at`, the day the material was
   live) and seed unshifted; `redate_sql` stays tested for a shift. After the fix two independent
   runs gave identical `edition_items` hashes and identical normalised frame digests.
2. **`next_compose_at = null` per issue (design + studies) leaves the bench's job `pending`.**
   `schedule_due`'s `_seed_unscheduled` seeds a next slot and enqueues an `ingest` whose lower id
   wins the tick's single claim (`jobs` showed id 2 ingest, id 4 compose pending; 90 s with
   `--keep`). Fix: park `next_compose_at` 3650 days out; no scheduled job is enqueued.
3. **Normalising `page_plan` needed two passes.** Cut ids are edition-derived and appear in dict
   keys (`item.<id>.cut.<hex>.total`, primitive number keys, ledger keys), and 7 of 15 ledger cut
   ids are candidate cuts no printed body carries (two 70 s `--keep` runs and two plan dumps ≈ 4 min
   to find). Printed cuts normalise to a digest of the body without the volatile fields; ledger-only
   cuts to a digest of their masked key/value context.
4. **Static wall reds, each ~10–60 s**: raw `subprocess` in scripts (parity red → `harness.core.proc.run`);
   `explain_non_gates.py` 711/700 (parameter-proofs red → split the two composition probes into
   `scripts/explain_non_gates_probes.py`); `census.py` 933/929 at its recorded debt (parameter-proofs
   red → split the hand `CLASSES` map into `evidence/projection/census_classes.py`, 777/929);
   pyrefly ignores on sibling imports (house pattern free in `scripts/`, one registered row needed
   for `evidence/projection/census.py`); `static_delta` PASS after.

**Waited.** `make verify-changed BASE=c7178e1f5` fell back to the whole suite ("no test is
attributable … evidence/projection/census.py has no static importer") and hit my 650 s cap; I did
not rerun it — the owning tests were run directly (157 passed). `make tip-audit ARGS=--require-tip`
is 65/66: the one red is the `suite` check (`evidence/suite_green.json` stale at `e058b069`), which
wants `make land-suite` on a clean tree (~749 s whole-suite run, skipped per the lane rule).

**Could not find.** No `compose.<family>` spans on this tree (lane A not landed), so all eight
family rows record `measured: false` with the reason; nothing to invent. No way to reproduce the
studies' live-fetched pool (dev DB's newest fetch is 6 days older); the frozen pool's real p50 is
46.26 s vs the studies' 47.1–48.1 s.

**The one deletion I believe in.** The probe's raw `subprocess` calls and the `as X as X` re-export
block in `compose_bench.py`: the pure API now lives once in `compose_bench_summary.py`, the probe
imports only what it uses, and process calls go through `harness.core.proc.run`.

**Three lines for the next lane (C — the pin).**
- Mirror `harness/perf/bench.json` keys: `compose_p50_ms`, `families.<stage>.share` (fraction, only
  when `measured: true`), `pool_sha` (exact match or refuse as not comparable), `n`, and the
  page-side pair `edition_items.sha256` + `page_plan.sha256`.
- The 5-issue median includes the history effect: warm issues fall from ~48 s to ~12 s by issue 5;
  use median not mean and expect a raise-requires-reason row when warm-up count or pool changes.
- `make bench ARGS="--record"` needs `n >= 5` and refuses a summary without `n`/`pool_sha`;
  `TDT_PERFORMANCE_DIR` is `/tmp/bench/perf` (0600 dir; the recorder refuses a loose one).

**Estimates.** One bench run ≈ 5 min (evidenced: 277 s baseline, 292/300 s repeats). `check_perf`
gate time ~0.05 s (unevidenced — JSON vs JSON). Lane A family rows appear with no probe change if
its stage names equal `FAMILY_STAGES` (unevidenced — read from design §1a, not run).

## 10. Tools I did not use, and why

**Recorded after the fact from this log's own commands.** A verb the log never mentions is
marked unknown: the log cannot tell whether that verb was unneeded or simply unrecorded.

- `make find` — `not_known`: this row was derived from the log's own commands after the lane closed
- `make explain` — `not_known`: this row was derived from the log's own commands after the lane closed
- `make cost` — `not_known`: this row was derived from the log's own commands after the lane closed
- `make verdict` — `not_known`: this row was derived from the log's own commands after the lane closed
- `make lanes` — `not_known`: this row was derived from the log's own commands after the lane closed

## LOG

No block was written while the lane ran; the log above is prose. The opening row is stamped
derived from the commit that first added this log, which is a real anchor and not a
remembered clock; the command row is stamped `none` because the log records no clock for it.

```jsonl
{"t": "2026-12-16T21:56:38-05:00", "stamp": "derived", "why": "lane start"}
{"t": null, "stamp": "none", "cmd": "make verify-changed BASE=c7178e1f5", "why": "fell back to the whole suite (no test is attributable: evidence/projection/census.py has no static importer) and hit the 650 s cap"}
```
