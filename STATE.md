# STATE — lane compose-walk-speed-1-pass2 (FINAL)

Base `origin/land/final5` @ `4be8047f5`; lane/compose-walk-speed-1 @ `65d989d74` merged. No merge,
no push.

## Result at this tree (FINAL commit 7c4f3ee82 + this doc commit)
- Blocker 1: `arrange.walked` falls back to serial steps (`compose_batch.serial_steps`) when
  `compose_at.batch` is absent; the three walk files 6 passed (red baseline 5 failed, 1 passed).
- Blocker 2: `fanout._capacity_width` parents[3]; width = explicit > env > `Settings.compose_workers`
  > rung (`laptop-shared` → 2); `ProcessExecutor` live in the bench (`width 2`).
- Followups: `slice_indices`/`place`/`reap` helpers + fake-pool `map` tests (order, daemon, reap,
  timeout, EOF), `RECV_TIMEOUT_S`, `compose_key` style/cuts red proofs, colophon-once call counts
  (reviewer mutation red), docs wording (RSS not measured; page_plan bytes identical from stacked
  tip on; edition_items identical to base).
- Latent merge reds fixed: `test_telemetry_stages` (7 performed families after amendment 38),
  `test_curated_settle_cost` (executor kwarg on stub; probe bound `<= {0, 1}` due to memo hit).
- §6 `docs/projection-layer-design.md` re-quoted to the merged census (96 universe, 88 orphans,
  38 different, explain 87|42|11|20|14, tip-audit 98|26|4|13|55, wall inputs 37/70/122/40,
  explain map 19 863 B); concepts regenerated; `test_projection_census.py` 10 passed.
- Bench (n=5 warm, no --record, fanout live, load 5.8–6.3): p50 4984 ms; per-issue 4984 8823
  5485 2108 1931; edition_items sha b04f7af9 = base; page_plan normalized 1967270 B = stacked tip.
- Checks: `check-sizes-changed BASE=4be8047f5` exit 0 (arrange.py 334/335); `static_delta --base
  4be8047f5` PASS; seam gate no touches; `verify-changed` static green, tests killed at 4000 MB
  cap (642 files, peak 4002 MB, exit 137); owning suites 32 + 28 passed; `rederive.py` clean at
  the final commit (census 96, EXPECTED 173, reachable 311, report --check green, walls 0 stale);
  `tip-audit --require-tip` 69/70 (suite receipt = lander's); `make log-lint` our log clean.

## Next command
None for the lancer: reviewer reads `evidence/worklogs/lanes/compose-walk-speed-1-pass2.md`
and branch `lane/compose-walk-speed-1-pass2`.
