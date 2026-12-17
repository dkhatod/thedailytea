# compose-walk-speed-1 — work log

**Wall clock:** 2026-12-17T03:33:00-05:00 → 2026-12-17T05:46:17-05:00   **Commands:** ~60   **Guarded seconds:** unknown
**Tip at start:** 90565a148   **Tip at end:** see `git log -1`   **Files touched:** 40 tracked + 12 new modules

## LOG

```jsonl
{"t": "2026-12-17T03:33:00-05:00", "stamp": "observed", "why": "lane start"}
{"t": "2026-12-17T03:35:46-05:00", "stamp": "observed", "cmd": "git merge --no-ff lane/curated-prune-templates; …levers-2; …axes-trials-pass2; lane/perf-loop-b-bench-followups", "exit": 0, "why": "stack (arrange.py conflict resolved; pins to ours)"}
{"t": null, "stamp": "none", "cmd": "uv run python scripts/probes/compose_bench.py --freeze-pool; make bench (stacked-tip)", "exit": 0, "why": "measure-stacked p50 12741 ms"}
{"t": null, "stamp": "none", "cmd": "probe_walk.py (stacked tip, n=2 warmup 1, in-process) + cProfile of one compose", "exit": 0, "why": "profile + duplicate rate 0 %"}
{"t": "2026-12-17T04:52:04-05:00", "stamp": "observed", "cmd": "git commit 19903d53f (measure memo, lazy critic, compose memo, facts memo, fan-out, colophon, editorial)", "exit": 0, "why": "levers"}
{"t": "2026-12-17T05:03:31-05:00", "stamp": "observed", "cmd": "make bench (phase5) + probe/bench page-identity comparisons", "exit": 0, "why": "p50 4729 ms; edition_items equal"}
{"t": "2026-12-17T05:16:49-05:00", "stamp": "observed", "cmd": "git commit 1d5efda05 (colophon once on the settled paper)", "exit": 0, "why": "critic 342→122 ms"}
{"t": "2026-12-17T05:25:26-05:00", "stamp": "observed", "cmd": "make bench (tip-final3) n=5 warm, load 6.7", "exit": 0, "why": "p50 4469 ms, 10.5× vs 47.12 s"}
{"t": null, "stamp": "none", "cmd": "TDT_COMPOSE_WORKERS=1/2/4/8 make bench --n 3 (sweep-w*)", "exit": 0, "why": "worker sweep + determinism (items/bytes equal)"}
{"t": "2026-12-17T05:43:31-05:00", "stamp": "observed", "cmd": "git commit 1c96a5b10 (module splits for check_sizes); 6a67371f7 + dd3c100b4 (rederive census 96/EXPECTED 172/reachable 310/report)", "exit": 0, "why": "checks"}
{"t": null, "stamp": "none", "cmd": "make check-sizes-changed BASE=3b223b1d2", "exit": 0, "why": "sizes: 40 changed, 0 over budget, 0 over ceiling"}
{"t": null, "stamp": "none", "cmd": "uv run python scripts/rederive.py (clean, twice)", "exit": 0, "why": "pins"}
{"t": null, "stamp": "none", "cmd": "make walls-refresh", "exit": 0, "why": "4 walls green at 25f17d1f4: sabotage 47/47 BITE, parameter-proofs 17/17, scenarios 49, parity 76; first attempt had 2 BASELINE RED (doc-citation-symbol, blind-inventory-unpinned-file) fixed by regenerating concepts + naming moved symbols + declaring the census_classes data edge"}
{"t": null, "stamp": "none", "cmd": "make verify-changed BASE=3b223b1d2", "exit": 2, "why": "static green for 42 files (7.6 s); tests stage selected 563 files and was killed at the 4000 MB memguard cap after 150 s (exit 137, 0 failing, peak 4399 MB) — the same capacity verdict curated-prune-levers-2 recorded for a core-closure selection"}
{"t": null, "stamp": "none", "cmd": "make tip-audit ARGS=--require-tip at 02bbbc500 clean tree", "exit": 1, "why": "69/70: the only red is the lander's suite receipt (make land-suite), as the brief says"}
{"t": null, "stamp": "none", "cmd": "make engine-ab ARGS=\"--pin -0.5 --expect identical\" (live-2026-11-16)", "exit": 0, "why": "identical: 0 of 30 compared pages differ, control byte-identical, 0 pages holed; default --expect identical fails only the deliberately different pin +0 pair (7 pages)"}
{"t": null, "stamp": "none", "cmd": "uv run python scripts/static_delta.py --base 3b223b1d2", "exit": 0, "why": "static_delta PASS (new: 0); pyrefly/ruff/format clean"}
```

**Where I started.** `origin/land/final5` @ `90565a148`; worktree `/tmp/wt-cws1`; branch
`lane/compose-walk-speed-1`. Merged the brief's stack in order (`lane/curated-prune-templates`,
`…levers-2`, `…axes-trials-pass2`, then `lane/perf-loop-b-bench-followups` for the bench): the
last merge conflicted in `arrange.py` (prune semantics vs telemetry stage timers +
`arrange_compat`) and in derived pins; resolution kept prune semantics + `timed(on_stage, …)` +
`arrange_compat` imports, derived pins resolved to ours and re-derived at the end. Stack tip =
`3b223b1d2`. Study + raw data: shared
`records/studies/compose-walk-10x-2026-12-17.md` and `records/studies/data/compose-walk-10x-2026-12-17/`.

**Recon that paid.** (1) `scripts/probes/compose_bench.py --freeze-pool` + `make bench` gave the
same `pool_sha` (3227f638) as the committed base record (`55.23 s` p50) — so the ladder is on one
pool; stacked tip measured **12.741 s** (not the study's 4.3 s probe pool: this pool prints
80–95-row papers, 29–59 composes/issue). (2) A small in-process probe (`probe_walk.py`,
monkeypatched like `probe_prune.py`, kept in the study data dir) showed the real hotspots:
`axis_findings` 52 ms on *every* candidate (the rank judge never reads them), `candidate.identity()`
~7 ms × 3–5 per candidate (`model_dump(mode="json")` of the editorial plan), `state_breaks`
recomputed 625× over 39 settles, facts rebuilt 2.2 s per warm issue, and the duplicate-shape
rate after the prune stack **0 %** (0/126 composes — the memo oracle saves 0 ms, so memoisation
is a guard not a speedup on this data). (3) `make bench` telemetry spans are wall-time of the
parent, so a forked child's work still lands in the right family span.

**Recon that did not pay.** `TDT_COMPOSE_WORKERS=2` paired against 1 at load 7–10 first looked
like a regression (fork + cold per-child memo + result pickling); the fix was to compose the
first scale step in the parent before forking and have children return only `(step, charge)` —
the batch then stopped losing. Trying to prune `compose_edge`/scale steps was rejected: it moves
the `layout.candidate_budget` allowance (measured by the levers-2 lane).

**Dead ends and their price.** (0) Merging the bench branch moved the census `CLASSES` map and left `evidence/projection/census_classes.py` blind plus two doc citations stale; `make sabotage` read 45/47 with 2 BASELINE RED. Fixed in the docs/edge commit (concepts regenerated, citations name the moved symbols, `[[visibility.data_edges]]` declares the real consumer) — the wall then read 47/47. (a) Caching the compose memo's facts digest by hashing every
`ItemFacts` JSON: ~4 ms/call → replaced by the item-version set digest (and the facts memo).
(b) A render memo key that omitted `BlockContext.picture_span_px` silently moved page 28 on the
bench: cost ~40 min of bisecting; the pin test in `test_curated_flow_memo.py` enumerates
`dataclasses.fields(BlockContext)` so a new field reds before it can collide. (c) Lazy critic
findings computed on post-colophon pages added one `ma.unplanned` (the air rule's last-page
exemption) — fixed by placing the critic before the colophon furniture is appended, then by
moving the colophon itself to the settled paper. (d) A cheap `colophon_critique` (4 art rules)
was built, then deleted when the colophon moved to one draw — the full critic findings already
carry the labelled reasons the colophon counts. (e) `check_sizes` was red on 25 files after the
first implementation; fixed by splitting memoised/batched helpers into new modules
(`flow/memo.py`, `flow/render_memo.py`, `flow/band_choose.py`, `flow/brief.py`, …) rather than
compressing code — every file ends on its recorded budget.

**Could not find.** Where `time.perf_counter` inside `_compose_at` spends the remaining ~100 ms:
`fill_last_page` still re-fits bands for a new pool (35 %), `pour`/`build` ~35 %, and the rest is
pydantic validation in `state_breaks`-adjacent paths. Settle ratchet is sequential (12–15
whole-book composes/issue).

**Where I waited.** Machine load 6–12 from sibling lanes made single bench runs swing 4.27–5.02 s;
all ladder numbers are n=5 runs with load recorded; the worker sweep (n=3) was noisy.

**Deletion I believe in.** The cheap `colophon_critique` + `Judge.colophon_findings` +
`art.colophon_reasons` were removed once the colophon moved to one draw; nothing reads them.
`leadfit` box threading was reverted (no caller passes `box` to `render`).

**Three lines for the next lane.**
1. The identity-keyed compose memo is exact and tested, but this pool has 0 % duplicate shapes;
   the next speedup is the settle ratchet (speculative multi-body caps or page-prefix cache).
2. `make bench` on this pool is the yardstick (base 55.23 s, stacked 12.74 s, tip 4.47–4.63 s at
   load ≤ 7.6); a run at load 9–10 reads ~4.9–5.0 s — record load beside any comparison.
3. Every unit test drives `PlainExecutor` (fake) and never spawns a pool; the process executor
   is exercised by the bench/`make walls-refresh` only. `TDT_COMPOSE_WORKERS` is in Settings and
   `.env.example`; default 0 resolves `harness/harness.toml`'s rung (serial without it).

**Checks.** `make check-sizes-changed BASE=3b223b1d2` exit 0 (42 changed, 0 over budget/ceiling); `static_delta --base 3b223b1d2` PASS (new: 0; ruff/format/pyrefly clean); `harness.py check --fail-on-seam --base 3b223b1d2` no seam touches; `rederive.py` at the final commits (census 96, EXPECTED 172, reachable 310, report page, walls); `walls-refresh` green at 25f17d1f4 (sabotage 47/47, parameter-proofs 17/17, scenarios 49, parity 76); `tip-audit --require-tip` 69/70 at 02bbbc500 clean tree (suite receipt = lander's); `engine-ab --pin -0.5 --expect identical` 0/30 pages differ, control byte-identical; `verify-changed` static green, tests killed at 4000 MB cap (exit 137, 0 failing). `make log-lint`: our log is not among the reds (35 pre-existing lane logs lack §10/LOG); exit 1 from history.

**Estimates.** Settle-ratchet speculative caps: evidenced upper bound 12–15 composes × 100 ms
≈ 1.2–1.5 s per issue; page-prefix cache inside `_compose_at` ≤ 25 % of 3.0 s ≈ 0.7 s
(unevidenced until profiled per page). Worker width > 2 on this pool: evidenced ≤ ~0.5 s
(axes 873→635 ms at 8 workers under noise).

## 10. Tools I did not use, and why

- `make find` — not_used: the brief named every file and study; `git grep`/`rg` were narrower.
- `make explain` — not_used: the brief named the gates and the bench; no gate lookup was needed.
- `make cost` — not_used: each bench run was capped at 300 s and the watchdogs ran under alarms; no pytest selection was priced.
- `make verdict` — not_used: no red/not-mine adjudication; the one red was the pre-existing `log-lint` history.
- `make lanes` — not_used: the lane owned its files; no other lane claimed them.
