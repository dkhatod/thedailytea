# STATE — lane compose-walk-speed-1

**Lane:** `lane/compose-walk-speed-1` @ base `origin/land/final5` = `90565a148`.
**Worktree:** `/tmp/wt-cws1`. Stack tip `3b223b1d2` (merged templates, levers-2,
axes-trials-pass2, perf-loop-b-bench-followups).

## Done
- Stack merged + `arrange.py` conflict resolved (prune semantics + stage timers + compat).
- Tip: compose p50 **4.469 s** on the frozen bench pool (`pool_sha 3227f638`, n=5 warm,
  laptop-shared 2 workers, load 6.7) vs stacked **12.741 s** and base floor **55.227 s**; target
  ≤ 4.70 s (10× study baseline 47.12 s). `edition_items` identical on all 5 issues; normalized
  `page_plan` byte lengths identical (sha equal except the per-run `binding` digest).
- Levers: facts memo (2 227→43 ms), request `MeasureMemo` (brief/render/band/identity/compose
  key/state_breaks/boxes_of), critic once on the printing paper (1 631→122 ms), colophon once on
  the settled paper, editorial fast paths + parallel alternates (813→306 ms), fork fan-out
  (`app/curated/fanout.py`; scale steps / fill rungs / axis trials / editor alternates) driven by
  the capacity rung with `TDT_COMPOSE_WORKERS` override.
- Study `records/studies/compose-walk-10x-2026-12-17.md` + data dir; worklog
  `evidence/worklogs/lanes/compose-walk-speed-1.md`; docs in `.env.example` and
  `docs/composition-engine-operating.md`.
- Splits keep every changed file on its `size_budgets.json` budget (`check_sizes --changed
  3b223b1d2` exit 0); ruff check/format clean.
- Pins re-derived (census 96, EXPECTED 172, reachable 310, report page).

## Next command
Done: walls green at 25f17d1f4; tip-audit 69/70 (suite receipt is the lander's); verify-changed
static green, tests killed at the 4000 MB cap (exit 137, 0 failing); final bench HEAD p50
4 562 ms; engine-ab --pin -0.5 --expect identical 0/30 pages differ. Nothing left to run; do
not merge or push.

## Open question
None blocking. Under load 8–10 the same tip measures 4.81–5.02 s — the machine is shared; report
the load beside the p50. Next lever is the sequential settle ratchet (~40 % of the tip).
