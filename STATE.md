# STATE — lane/prune-2

**Base:** `f96998ca6` (`origin/land/final5`). **Branch:** `lane/prune-2` in `/tmp/wt-prune2`.
**Unpushed, unmerged.**

**Next command:** nothing owed; the three commits are the lane. `make tip-audit ARGS=--require-tip`
at the tip commit.

## What exists

- `harness/report/test-taxonomy-queue.json` regenerated with the shared `--lake`/`--memory`
  read-only: **414 rows** (146 redundant, 268 unproven), weak_evidence 200, cuts 414/214/83/19.
- `scripts/test_taxonomy.py` — `PINNED["backend/tests"]` 416 → 414; reason records the pin falling
  twice and names why the other 134 non-chain `redundant` rows are NOT pruned (they rest on one
  generic mutant 86-90 tests kill incidentally).
- `docs/test-taxonomy.md` — the pin record paragraph ("fallen twice") and the evidence/cost
  numbers re-read at 414.
- Deleted (exact duplicates, body-identical replacements):
  - `backend/tests/test_layout_look_width.py::test_a_legacy_block_with_neither_key_still_saves`
    (copy of `test_the_default_preset_is_valid`; both `validate_layout(DEFAULT_LAYOUT)`), plus its
    `KNOWN_UNASSERTED` row in `backend/tests/assertions.py`.
  - `backend/tests/test_picture_facts_10.py::test_a_photograph_like_ground_states_no_box` and its
    `photograph_like` fixture (identical to set 9's `smooth()` +
    `test_a_plain_picture_states_no_baked_text`, which stays: it runs without the OCR model).
- `scripts/tests/suppression_ratchet.py` — `FROZEN_OUT_OF_SCOPE_TYPE_IGNORES["backend"]` 382 → 380
  (two `# type: ignore[index]` went with the deleted fixture).
- `evidence/projection/census.json` re-derived (`scripts/test_taxonomy.py` 637 lines,
  orphan_lines 38437) and `docs/projection-layer-design.md`'s §3 row for it updated.
- `evidence/worklogs/lanes/prune-2.md`.

## Verified

- owning tests (5 files) 125 passed; taxonomy/test_value/projection_census 67 passed; parity trio
  76 passed; `test_taxonomy.py --check` green; ruff 0, format 0, pyrefly 0; `check_sizes --changed
  land/final5` 0 over; `make walls-refresh`; `make tip-audit ARGS=--require-tip`.
