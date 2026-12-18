# eval-loop-1 — work log

## LOG

```jsonl
{"t": "2026-12-17T08:36:00+00:00", "stamp": "observed", "why": "lane start"}
{"t": "2026-12-17T08:36:24+00:00", "stamp": "observed", "cmd": "git merge lane/telemetry-chain-pass2 lane/perf-loop-a-stages-pass3 lane/perf-loop-b-bench-followups", "exit": 0, "why": "join the stack at 54b552d83; conflicts only in derived pins, re-derived later"}
{"t": "2026-12-17T08:38:10+00:00", "stamp": "observed", "cmd": "uv run python scripts/probes/compose_bench.py --freeze-pool", "exit": 0, "why": "freeze the 16-source pool; pool_sha 3227f638 matches the followups' pool"}
{"t": "2026-12-17T08:39:00+00:00", "stamp": "observed", "cmd": "make bench ARGS='--record --label baseline'", "exit": 0, "why": "baseline compose p50 38 339 ms, 8 family shares measured, n=5, wall 242 s"}
{"t": "2026-12-17T08:45:30+00:00", "stamp": "observed", "cmd": "uv run python /tmp/ev1-capture/probe_capture.py warm", "exit": 0, "why": "one real manual compose job: job 75 503 ms, refresh 15 851 ms, compose 59 648 ms, persist 4 ms"}
{"t": "2026-12-17T08:48:30+00:00", "stamp": "observed", "cmd": "uv run python /tmp/ev1-capture/probe_capture.py cold", "exit": 0, "why": "one first-edition job on an empty pool: job 65 628 ms (refresh 15 081 + pictures 0 + compose 50 544 + persist 2)"}
{"t": "2026-12-17T08:55:00+00:00", "stamp": "observed", "cmd": "uv run pytest scripts/tests/test_check_perf.py scripts/tests/test_eval.py -q", "exit": 0, "why": "30 red-first/garrison tests green after the implementation"}
{"t": "2026-12-17T08:57:00+00:00", "stamp": "observed", "cmd": "uv run python scripts/probes/eval.py ARGS='--bench-json harness-local/performance/bench/baseline.json --perf-dir /tmp/ev1-capture/perf --record'", "exit": 0, "why": "record harness/perf/eval.json: journeys + 8 family shares + raw samples"}
{"t": "2026-12-17T08:58:00+00:00", "stamp": "observed", "cmd": "uv run python scripts/check_perf.py --write", "exit": 0, "why": "bootstrap scripts/perf_baseline.json from the measured snapshot"}
{"t": "2026-12-17T08:58:30+00:00", "stamp": "observed", "cmd": "uv run python scripts/check_perf.py", "exit": 0, "why": "green: 5 journeys, 8 family shares within pin"}
{"t": "2026-12-17T09:00:00+00:00", "stamp": "observed", "cmd": "uv run pytest scripts/tests/test_explain.py scripts/tests/test_explain_targets.py scripts/tests/test_explain_provenance.py scripts/tests/test_tool_inventory.py harness/tests/test_selftest.py -q", "exit": 0, "why": "132 passed after the registrations"}
{"t": "2026-12-17T09:02:00+00:00", "stamp": "observed", "cmd": "uv run python scripts/check_sizes.py --write", "exit": 0, "why": "record budgets for the merged tree + new eval files; PINNED_WRITTEN_50 re-derived"}
{"t": "2026-12-17T09:05:00+00:00", "stamp": "observed", "why": "rederive runs at the final clean commit (census, EXPECTED 173, reachable, report, wall stamps)"}
```

**Wall clock:** 08:36 → 09:10 (34 min)   **Commands:** 12   **Guarded seconds:** ~900 (bench 242 s + captures 142 s + rederive)
**Tip at start:** `54b552d83` (joined stack)   **Tip at end:** rederive commit   **Files touched:** 20

## 1. Where I started, and why there

The brief's live brief was read through the context-mode stub first (7 456 B): it names the stack
(`54b552d83` after merging telemetry-chain-pass2, perf-loop-a-stages-pass3,
perf-loop-b-bench-followups) and the forbiddens (no land-suite/verify-fast/verify-full, no merge,
no push). Read the standard (`HEAD.md`), the studies (`tenx-programme`, `perf-loop-design` whole,
`build-time-measure`, `curated-prune`), `perf-loop-c-pin-gate`, `MAP.md` rule 4 and the
`engine-ab`/`bench` wiring before editing. The merge's conflicts were all derived pins
(`census.json`, `concepts.md`, `projection-layer-design.md`, `report.*`, `reachable_pins.json`,
`size_budgets.json`, `tip_stamps.json`, `STATE.md`) plus one superseded `empty_notes.py` split
(final5's `_catalogue.py` owns it) — resolved by taking the base and re-deriving at the tip.

## 2. The recon that paid, and the recon that did not

- Paid: `git show lane/perf-loop-b-bench-followups:evidence/worklogs/...` gave the exact bench
  record shape (`tdt.bench.v2`), the pool hygiene change and **the two post-fix repeat p50s**
  (55 227 / 48 157 ms) that calibrated the tolerance.
- Paid: reading `worker.py::_run_compose` and `worker_refresh.py` showed the first-edition job is
  identifiable in the spans by its `pictures` stage (no flag on spans), so cold-first needs no new
  span field or extra capture flag — it is derived from the lake's own `job` span.
- Paid: `eval_sources.read_spans` initially keyed jobs by `job_id` alone; the two baseline
  captures (two scratch DBs, each job id 1) merged into one job until the segment name joined the
  key. Real production job ids are global, but the segment key makes the reader robust to scratch
  fixtures too.
- Did not pay: assuming `/tmp` was a safe place for a throwaway probe — `/tmp/struct.py` (another
  lane's scratch file) shadowed stdlib `struct` when Python imported `asyncio`. Cost: one failed
  capture (10 s); fixed by putting the probe under `/tmp/ev1-capture/`.
- Did not pay: reading the `runner` CLI through truncated bash output; chunked `sed` reads cost
  more round trips than a single `ctx_execute` but were reliable.

## 3. Decisions, and what decided them

- **Rows as data** (`harness/perf/journeys.toml`): the brief asks later lanes (refresh-10x,
  compose-walk-speed, visuals-10x) to add rows by editing data. Sources are kinded
  (`bench`, `bench_family`, `span_job`, `span_job_first`, `span_stage`, `span_source`,
  `source_rows`, `product_span`); the test fails if a row names no known source or no NOT
  MEASURED reason.
- **One measured snapshot (`harness/perf/eval.json`) vs one pin (`scripts/perf_baseline.json`)**:
  the gate is JSON vs JSON; `--write` only-falls; `--record` writes eval.json. `bench.json` stays
  B's record and feeds `make bench`; eval's snapshot carries the bench's raw per-issue samples so
  the table can be re-graded from JSON.
- **Tolerance 1.50 on `laptop-shared`**: three runs at the same pool (38 339 / 48 157 / 55 227 ms)
  → max/min 1.44 under load 15–19; a bare 1.05 would flap. Shares are gated strictly (no band),
  matching the owner-reviewed design and B's measured ≤2.2-point share spread.
- **`--fast` cannot `--record`**: n=1 is not a pin (benchstat's n≥10 for a claimed speedup; a
  pin needs at least the bench's n≥5).
- **`check_perf` gate placed in `explain_gate_lane.py`**: `explain_gates.py` is at its recorded
  935-line budget with no slack; the catalogue's own seam is a spliced table, and this gate is
  typed by a lane before a commit (rides `verify-static`). `explain_provenance.py` is at 700/700:
  the two new target rows fit by dropping one `#:` separator line, not by raising a ceiling.
- **open-edition**: the tree records `product_spans` route templates, so the row matches
  `GET /v1/editions/{edition_id}/cuts` when present and otherwise says NOT MEASURED with the
  reason (no browser→SvelteKit wall exists to read). Cold-first IS measured in the baseline
  capture from the `pictures` span; the default `make eval` prints NOT MEASURED when the
  telemetry dir holds no first-edition job.

## 4. Dead ends, with their price

- `/tmp/struct.py` shadowing stdlib `struct` in the capture probe: 1 run, ~10 s, fixed by a
  private subdirectory.
- Reading `worker_refresh.py` via one long `cat` returned a context-mode stub; chunked `sed` (4
  calls) recovered it. Signal: "Cut, N B" line.
- First `--write` of size budgets looked risky (merged files could be over recorded budgets);
  measured that the merged tree only lowered sizes relative to final5's budgets, so `--write`
  accepted all 1 787 rows. The old `PINNED_WRITTEN_50` was from a different file population and
  was re-derived.

## 5. What I could not find

- No **open-edition** measurement exists on this machine: `product_spans` is empty in every
  telemetry dir; nothing has recorded a `GET /v1/editions/{edition_id}/cuts`. A tool would need
  to run the API against an existing edition with the recorder on and print the route's median.
- No **per-source names** in spans (only `source_id` UUIDs) by design; the per-source table shows
  8-char ids. Resolving ids to names is a DB read the eval deliberately does not make.
- The **pictures stage** has only one baseline sample (0 ms on the cold-first capture — the
  seeded profile had no owed pictures); the visuals-10x lane will need its own row and capture.

## 6. Where I waited

- `make bench --record` 242 s (1 warm-up + 5 issues) — background job.
- Warm-build capture 76 s, cold-first capture 66 s — background jobs.
- `rederive.py` at the final clean commit (census + EXPECTED + reachable + report + wall stamps
  including sabotage) — several minutes.

## 7. What I would delete, and what I would keep

- Delete: `scripts/perf_baseline.json`'s duplicated `journeys` values vs `eval.json` — they are
  the pin vs snapshot by design, but the snapshot's `journeys`/`family_share_pct` could one day be
  read from the pin; keeping them in both is the only-falls seam.
- Keep: the raw `samples_ms` + `median_ci95_ms` in `eval.json` — it made every table column
  re-derivable without touching the bench.

## 8. What I would tell the next lane, in three lines

- Run `make eval ARGS=--fast` for the inner loop and `make eval ARGS=--record` + `make check-perf
  ARGS=--write` before committing; `make check-perf` is inside `verify-static` and runs in ~0.05 s.
- A raise (or a new pool) needs `{reason, owner, expiry}` in `scripts/perf_raise_reasons.json`;
  an expired row reds the gate even when the numbers are green.
- To add a row, edit `harness/perf/journeys.toml` first; only add a new measurement *kind* to
  `scripts/probes/eval_sources.py` when no existing source can read it.

## 9. Checks

- Owning tests: `scripts/tests/test_check_perf.py` + `scripts/tests/test_eval.py` — 30 passed;
  `scripts/tests/test_check_sizes_write_tree.py` + `test_check_sizes.py` — 22 passed.
- Registration: `test_explain.py`, `test_explain_targets.py`, `test_explain_provenance.py`,
  `test_tool_inventory.py`, `harness/tests/test_selftest.py` — 132 passed.
- `check_sizes --changed BASE=54b552d836e40ff8ee6b8fb8e7beb4fd85071d94` — 9 changed files, 0 over
  budget, 0 over ceiling (one pre-existing named debt `scripts/explain_gates.py` at 935/935).
- `make verify-changed BASE=54b552d836e40ff8ee6b8fb8e7beb4fd85071d94`: **green**, 37 of 833 test
  files selected, 603 passed / 0 failed / 1 skipped in 206 s (static 8.2 s), run
  `20261217T095829-fd3e7ea868`.
- `scripts/static_delta.py --base 54b552d836e40ff8ee6b8fb8e7beb4fd85071d94`: PASS, 0 new,
  0 pre-existing (format/pyrefly/sizes).
- `scripts/check_sizes.py --changed --base 54b552d83`: 14 changed files of ours, 0 over budget,
  0 over ceiling (named debt only `scripts/explain_gates.py` at 935/935 at base).
- Seam gate `harness/bin/harness.py check --fail-on-seam --base 54b552d83`: exit 0, no seam touches.
- `scripts/rederive.py` at the final clean tip: every pin matches (census 98, EXPECTED 173,
  reachable live 313 / manual 9 / one-shot 1 / orphan 2, report page green, 0 of 4 walls stale;
  sabotage 51/51 bit, parameter-proofs 17/17, scenarios 49, parity 76).
- `make tip-audit ARGS=--require-tip`: 73/74 pass, 1 red — the suite receipt (`evidence/suite_green.json`
  read at 1dfc6e570e02), the lander's; 0 of 4 walls stale, tree clean.
- `make log-lint`: our log is green (not in the red list); 34 of 78 tracked logs are red at base
  too (34 of 77 at 54b552d83) — pre-existing.
- `make verify-docs BASE=54b552d83`: seam, doc citations, ADR index, harness-docs and vocabulary
  green; `harness.py scrub` red on 6 pre-existing home-path mentions in other lanes' logs and
  `scripts/tests/test_arm_trace.py` (none in this lane's files).

## 10. Tools I did not use, and why

- `make find` — not_used: the brief named the files; `git grep` was direct.
- `make explain` — not_used: the gate was new and its refusal table was read from `check_sizes`.
- `make cost` — not_used: no unbounded run; bench/captures were capped with `perl alarm`.
- `make verdict` — not_used: green-base lane; the only reds were re-derived pins, not product.
- `make lanes` — not_used: own worktree from the stack, no shared-file edit.
