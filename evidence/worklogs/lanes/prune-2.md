# lane/prune-2 — the deletion queue pruned for real: 416 → 414

**Base:** `f96998ca6` (`origin/land/final5`). **Branch:** `lane/prune-2` in `/tmp/wt-prune2`.
**Reckoning:** ~25 min, 3 commits.

## What the queue actually says

Read `harness/report/test-taxonomy-queue.json` (416 rows: 148 redundant, 268 unproven), the 5
committed kill maps (`harness/report/sources/kill-map/`) and `scripts/test_value.py::_redundancy`.
Every one of the 148 `redundant` rows is a `subset:` row; 12 name a replacement that is itself
queued (the chains), 136 name a load-bearing replacement. Counting the mutants each row kills
straight from the maps showed the whole 136:

| replacement | rows | the ONE/TWO mutant they all kill | tests that kill it |
|---|---|---|---|
| `test_layout_service.py::test_the_retired_feed_types_key_is_dropped_before_the_gate_and_nothing_else_is` | 80 | `layouts.py::cmp@174#0`, `cmp@198#0` (schema ≠, section isinstance) | 90 / 86 |
| `test_picture_kind.py::test_an_animation_is_measured_from_the_files_own_frames` | 50 | `picture_quality.py::negate@213#0` (`width <= 0 or height <= 0`) | 50+ |
| `test_matte_refusals.py::test_the_minimum_is_the_most_permissive_row_not_the_strictest` | 6 | `matte.py::cmp@204#0` (`row.kind == kind`) | 9 |

So the "subset" holds only because both tests incidentally pass a valid layout / a positive-size
picture / a matching row kind through generic validation. Their named replacements assert other
behaviour (`test_the_retired_feed_types_key…` never validates `DEFAULT_LAYOUT`; the animation test
never asserts `small_size`, accent, blur or provenance) and would NOT catch their breaks.
**Those 134 were skipped**, not deleted, and the reason is now in the pin and in
`docs/test-taxonomy.md`.

## What was deleted (reading bodies, not kill-sets)

Canonicalising each test body (helper calls replaced by the helper's own body hash) over
`backend/tests/test_*.py` found exactly two duplicate groups that touch the queue:

1. `backend/tests/test_layout_look_width.py::test_a_legacy_block_with_neither_key_still_saves` —
   body-identical to `backend/tests/test_layout_service.py::test_the_default_preset_is_valid`
   (both `validate_layout(DEFAULT_LAYOUT)`; a third copy went in the previous prune). Deleted the
   look_width copy + its `KNOWN_UNASSERTED` row in `backend/tests/assertions.py`.
   **Promise held by the keeper:** the shipped default layout passes `validate_layout`.
2. `backend/tests/test_picture_facts_10.py::test_a_photograph_like_ground_states_no_box` — its
   fixture `photograph_like()` is byte-identical to set 9's `smooth()` and the test body is
   `measure(png(...)) → baked_text == ()`, identical to
   `test_picture_facts_9.py::test_a_plain_picture_states_no_baked_text`. Kept set 9's: set 10 has
   a module-level `skipif(not available())`, set 9 runs without the OCR model.
   **Promise held by the keeper:** a photograph-like ground states no baked text box.

Lines (numstat): `test_layout_look_width.py` 0/-5; `assertions.py` 0/-1;
`test_picture_facts_10.py` +2/-30 (helper + test gone, docstring rewrapped, so two
`# type: ignore[index]` went too → `suppression_ratchet.py` `FROZEN_OUT_OF_SCOPE_TYPE_IGNORES`
`backend` 382 → 380 in the same commit).

## Queue regeneration and pin

`uv run python scripts/test_taxonomy.py --queue --lake <main checkout>/.cache/
tdt-visibility/visibility.duckdb --memory …/memory.jsonl` (nodeid collection refreshed with
`value_signals.collect` first: a fresh worktree has no `.cache/`). Result: **414 rows** (146
redundant, 268 unproven), weak_evidence **200**, cuts **414/214/83/19**, cost `present: true`
(143 612 lake rows, 4 411 tests with a duration; 233 of 414 rows priced, was 214).
`PINNED["backend/tests"]` 416 → 414, `--check` green.

## Checks

- owning tests: `test_layout_look_width.py`, `test_layout_service.py`, `test_picture_facts_9.py`,
  `test_picture_facts_10.py`, `test_picture_kind.py` — **125 passed**.
- `pytest scripts/tests/test_taxonomy*.py scripts/tests/test_test_value*.py
  scripts/tests/test_projection_census.py -q` — **67 passed**.
- parity trio (`test_static_argv_parity.py`, `harness/tests/test_selftest.py`,
  `test_primitive_duplication.py`) — **76 passed**.
- `scripts/test_taxonomy.py --check` — green, exit 0.
- `uv run ruff check .` 0; `ruff format --check .` 0 (2358 files); `pyrefly check` 0 errors.
- census re-derived (`evidence/projection/census.json`: `test_taxonomy.py` 637 lines, orphan_lines
  38437) and `docs/projection-layer-design.md` §3 row updated.
- `check_sizes --changed land/final5` 0 over; `make walls-refresh`; `make tip-audit ARGS=--require-tip`.

## Left alone, with why

- `test_curated_facts.py::test_an_episode_title_keeps_its_series_when_the_rest_is_only_a_number`
  ≡ `test_curated_titles_position.py::test_an_anilist_episode_prints_its_series_and_its_number`,
  `test_sources_rules.py::test_garbage_is_rejected_with_a_stable_code` ≡
  `test_substack_profile_links.py::test_substacks_own_host_is_refused_without_a_profile_handle`,
  and the three `test_composition_pipeline.py` window refusals: real duplicates, but in files no
  kill map reaches — they are not queue rows and deleting them would not move the pin. A
  separate lane (or a map) should own them.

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
{"t": "2026-12-16T12:29:44-05:00", "stamp": "derived", "why": "lane start"}
{"t": null, "stamp": "none", "cmd": "uv run python scripts/test_taxonomy.py --check", "exit": 0, "why": "pin 416 -> 414 holds"}
```
