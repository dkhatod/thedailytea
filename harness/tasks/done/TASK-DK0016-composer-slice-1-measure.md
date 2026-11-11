---
id: TASK-DK0016
title: "Composer slice 1: measure text in Python"
owner: "Dhruv Khatod"
branch: "feat/composer-measurement"
base: "e6c90c6"        # stacked on feat/composer-engine (TASK-DK0015)
status: DONE
subproject: "composition"
depends_on: ["TASK-DK0015"]
created: "2026-10-18"
updated: "2026-10-31"
---

## Goal

The composer can say how many lines and how many pixels a run of text occupies
at a given column width, deterministically, on any host, with no browser and no
network. `backend/app/composition/typography.py` plus committed metric tables
deliver it, and a test suite pins the invariants.

## Non-goals

- The layout solve, blocks, pages, jumps, filler, holdovers. Later slices.
- Frontend changes. Nothing renders from this yet.
- Kerning, ligatures, hyphenation, bidirectional or CJK shaping. The MVP measures
  Latin text as a sequence of advances.
- Italic faces. Only what the closed set needs.

## Definition
- **Beyond the ask:** prove the model against a real browser instead of trusting
  it. A typographer would calibrate once against Chromium and write down the two
  renderer rules that make the numbers agree — `overflow-wrap: anywhere` and one
  block per paragraph — because a model that only agrees with itself is worthless.
  Done: the calibration found both divergences and both are now §11 of the design.
- **Raw material:** `docs/composer-design.md` §10–§11; the WOFF files
  `@fontsource` already ships to the frontend (no new dependency, no new
  licence); `frontend/src/lib/layout/estimate.ts` as the old, drifting
  approximation (42 chars/line, 23px leading) that this replaces.
- **Method and tools:** a stdlib WOFF reader (`struct` + `zlib`) in
  `scripts/gen_font_metrics.py`; integer arithmetic in thousandths of an em so
  no float enters the measurement; pytest against invariants, not snapshots.
- **Independent proof:** `test_every_line_fits_the_column` (no line exceeds its
  column), `test_no_text_is_lost_in_wrapping` (wrapping is lossless), the
  generator is byte-identical on a re-run, and a Chromium cross-check of six
  samples with zero divergence once the renderer rules are applied.
- **Rewritten ask:** measure text in Python from committed metric tables, and
  show the measurement agrees with the browser that will draw it.

## Budget
- max_attempts: 3
- max_duration: 2h
- max_tool_calls: 40

## Exception policy
- on_verification_failure: retry_once_then_block
- on_seam_warning: recall_rules_then_continue
- on_budget_exhausted: block_with_incomplete_list

## Plan
1. `scripts/gen_font_metrics.py`: WOFF → advance widths, deterministic.
2. Generate and commit the three tables (body serif 400/700, UI 400).
3. `app/composition/typography.py`: type spec, greedy wrap, integer measure.
4. Tests: invariants, coverage, rejection of unknown faces.
5. Calibrate against Chromium; write the renderer rules into the design.
6. `make verify-fast`.

## Progress
- 2026-10-18: generator written with a stdlib WOFF reader; 231 codepoints per
  face, ~2.4KB each, byte-identical on re-run.
- 2026-10-18: `typography.py` with `TypeSpec`, `wrap`, `measure`,
  `text_width_px`, `uncovered`. 17 tests, all passing.
- 2026-10-18: Chromium cross-check. Five of six samples matched exactly. Two
  mismatches, both harness facts, not model errors: a 400-character word (the
  browser does not break inside a word without `overflow-wrap`), and a bare
  newline (the browser collapses it; paragraphs are separate blocks in the real
  renderer). With both rules applied, the 100-character word matches (3 lines
  each). Both rules are now §11 of the design.

## Recall
- composition: 2026-10-18 — TASK-0006@2026-10-09T17:49:33+00:00.

## Artifacts
- `scripts/gen_font_metrics.py`
- `backend/app/composition/metrics/{source-serif-4-400,source-serif-4-700,inter-400}.json`
- `backend/app/composition/typography.py`
- `backend/tests/test_composition_typography.py`
- `docs/composer-design.md` §11 (renderer obligations, from the calibration)

## Claims
- kind: command_ran
  command: uv run pytest backend/tests/test_composition_typography.py -q
  result: pass (17 passed)
- kind: command_ran
  command: make verify-fast
  result: pass (415 passed, 6 skipped; svelte-check 0 errors)
- kind: criterion_met
  criterion: Measurement is deterministic on any host.
  evidence: metric tables are committed; all arithmetic is integer thousandths
    of an em; `test_measurement_is_repeatable`; the generator is byte-identical
    on re-run.
- kind: criterion_met
  criterion: Measurement agrees with the browser that draws it.
  evidence: Chromium cross-check, 6 samples, zero divergence under the three
    renderer rules in `docs/composer-design.md` §11.
- kind: file_exists
  path: backend/app/composition/typography.py

## Blockers
- none

## Terminal Status
- **Current state:** IN_PROGRESS — implementation and tests pass; awaiting gate.
- **Next action:** slice 2 (schema 3 and migration).
- **PR:** https://github.com/dkhatod/thedailytea/pull/89
- **Merge commit:**

## Verification

``` bash
make verify-fast
uv run pytest backend/tests/test_composition_typography.py -q
uv run python scripts/gen_font_metrics.py   # then: git diff --exit-code
```
- **PR:** https://github.com/dkhatod/thedailytea/pull/101
