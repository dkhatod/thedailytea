# STATE — lane compose-prefix-cache-1-pass4 (FINAL)

Base `origin/land/final5` @ `d07086b32` merged onto `lane/compose-prefix-cache-1-pass3`
@ `103229ee7`; worktree `/tmp/wt-cpc1p4`; branch `lane/compose-prefix-cache-1-pass4`.
**No merge, no push.**

## Done

- **Merged the reviewed pass3 onto the moved tip.** The fetched tip was `682f0295c` at lane start,
  then another fetch showed land-72 moved `origin/land/final5` to `d07086b32`; the merge is
  against `d07086b32` (21 conflicts, not 20: the newer tip also conflicted on
  `arrange.py`, `test_telemetry_stages.py`, `docs/decisions.md`,
  `scripts/size_budgets.json` and `scripts/tests/test_check_sizes_write_tree.py`).
- **`backend/app/worker.py` (genuine)** — resolved to final5's merged shape: `worker_boot` split,
  `services.worker_refresh` (the pool-as-it-stands rule) and `JobTelemetry` spans together;
  **76 worker/telemetry tests pass** at the merged tree.
- **`Makefile`** both `bench` and `grab-probe`. **`harness/harness.toml`** final5's
  census-class edges. **`explain_provenance.py`** final5's door; the lane's `bench` row restored
  into `explain_provenance_rows.py`. **`rederive_docs.py`** final5's 4-step STEPS plus the lane's
  `flags` fix; same-tree-source test restored. **`arrange.py`** lane's newer curated walk kept.
- **Census class union:** final5's `census_classes*.py` split already has the `compose_bench.py`
  "different" row in `census_classes_perf.py`; all 89 lane keys match final5's 94. Budget 88
  unchanged (no 88->92 raise needed on this tip).
- **`docs/decisions.md` / `pyproject.toml` union:** ADR-0196 + telemetry entries and the
  `app.curated.fanout -> app.config` Provisional edge kept; `lint-imports` **15 kept, 0 broken**.
- **Budgets:** hand-raised five merged-over files (config 347, arrange 319, book 653,
  curated_compose 683, explain_provenance_rows 684); `size_pins.py --write` lowered 12 stale rows,
  dropped 1, re-pinned both >=50 hashes. **0 over budget, 0 over ceiling.**
- **Vulture @60:** base red from land-72's 10 findings + 4 lane findings triaged (2 baseline rows
  moved, dead `source_state.STATES` deleted, 11 proven false positives whitelisted, 5 stale rows
  dropped): ratchet **454 current / 0 new / 0 removed**, @100 green.
- **`verify-changed`:** after declaring the vulture-whitelist data edge it selects 613 test files
  (6715 tests) and ran at 2 workers (90 s: 219/6715 under shared capacity); stopped per the brief's
  memguard fallback — owning tests + static delta stand in.
- **Rederive at the final commit:** size pins, ADR index, concepts, census **100 in universe**,
  projection quotes, **EXPECTED 190**, reachable **338 live / 9 manual / 1 one-shot / 0 orphan**,
  report page, stamps; walls re-read **sabotage 59/59, parameter-proofs 17/17, scenarios 49**
  (green at `ce4026e2f`; parity kept). **0 of 4 walls stale.**

## Next command

Final commit checks and report; lander merges `lane/compose-prefix-cache-1-pass4`.
