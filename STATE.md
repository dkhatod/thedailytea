# STATE — lane compose-prefix-cache-1-pass4 (FINAL)

Base `origin/land/final5` @ `18fa51fe7` (land-73-continue; first merged at `d07086b32`, then
the tip moved during the resumed run) merged onto `lane/compose-prefix-cache-1-pass3`
@ `103229ee7`; worktree `/tmp/wt-cpc1p4`; branch `lane/compose-prefix-cache-1-pass4`.
**No merge, no push.**

## Done

- **Merged the reviewed pass3 onto the moved tip twice.** First fetch was `682f0295c`, then
  land-72 moved `origin/land/final5` to `d07086b32` (21 conflicts, merge `18d1d9fd3`); after
  an API/VPN blip the resumed tip was `18fa51fe7` (land-73-continue: extraction-probes-1-pass4 +
  curated-prune-levers-2-pass2; 15 conflicts, merge `071db02c0`).
- **`backend/app/worker.py` (genuine, first merge)** — final5's merged shape kept: `worker_boot`
  split, `services.worker_refresh` pool-as-it-stands rule and `JobTelemetry` spans together;
  **76 worker/telemetry tests pass** at the merged tree after both merges.
- **Second merge (15 conflicts):** kept the lane's newer `arrange.py` walk (counted_batch, memo,
  budget, paper_shape) with final5's `declined_offers` extraction; took final5's newer wording in
  ADR-39 / composition-engine / decisions / walk tests; kept `explain_provenance_rows`'s bench
  row; derived/docs/census/pins/state to final5 then re-derived.
- **Census class union:** final5's `census_classes*.py` split already carries `compose_bench.py`
  "different" in `census_classes_perf.py`; all 89 lane keys match; `census_classes_different.py`
  stays at 88 (no 88->92 raise needed on this tip).
- **`docs/decisions.md` / `pyproject.toml` union:** ADR-0196 + telemetry entries + lane's
  `app.curated.fanout -> app.config` Provisional edge; `lint-imports` **15 kept, 0 broken**.
- **Budgets:** same five hand-raised files recorded (config 347, arrange 314, book 653,
  curated_compose 683, explain_provenance_rows 684); `size_pins.py --write` lowered 12 rows,
  dropped 1, re-pinned both >=50 hashes. **0 over budget, 0 over ceiling** (59 changed).
- **Vulture @60:** base red from land-72's findings + lane findings triaged (2 baseline moves, dead
  `source_state.STATES` deleted, 11 proven false positives whitelisted, 5 stale rows dropped);
  ratchet **454 current / 0 new / 0 removed**; `backend/vulture_whitelist.py` declared as a
  `harness.toml` data edge for `scripts/tests/test_vulture_ratchet.py`, blind pin lowered
  16->15 and `BLIND_PINNED` 15. The blind-pin sabotage mutation was updated to match the new
  ceiling (`--only blind-inventory-pin-ratchet`: 1/1 BITE).
- **Rederive at the final commit:** size pins, ADR index, concepts, census **100 in universe**,
  projection quotes, **EXPECTED 190**, reachable **338 live / 9 manual / 1 one-shot / 0 orphan**,
  report page, stamps; walls re-read. **0 of 4 walls stale.**
- **Checks:** `tip-audit --require-tip` 81/82 (only red = lander's suite receipt), wall stamps
  current for all four walls.

## Next command

Final commit checks and report; lander merges `lane/compose-prefix-cache-1-pass4`.
