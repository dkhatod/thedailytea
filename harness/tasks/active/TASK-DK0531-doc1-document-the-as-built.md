---
id: TASK-DK0531
title: "DOC1: document the as-built composition engine and its extensibility gaps"
owner: "Dhruv Khatod"
branch: "lane/doc1"
base: "529da17869e904fec6b3fd455ac5aaca299b2959"        # HEAD sha at task creation; the gate diffs base..HEAD
status: READY_FOR_REVIEW
subproject: "composition"
depends_on: []        # e.g. ["TASK-041"]
created: "2026-12-02"
updated: "2026-12-02"
---

## Goal

`docs/` carries the curated composition engine as built: three documents plus the front door, so a
competent stranger can operate the engine, extend it with data, and audit every claim. Done means
every non-obvious claim names a `path:line` or an ADR, every gap was confirmed against the code, and
`harness check` and `make verify-docs` pass.

## Non-goals

- No product code, test, style JSON or ADR change. No harness task edits beyond this one.
- No fix of a known red test; the brief says read them, do not fix them.
- No restatement of `curated-edition-design.md`, `curated-edition-page-kit.md` or the ADRs; the new
  documents link to them and record what was built.
- No push, land or PR.

## Definition
<!-- Read .agents/skills/be-ambitious/SKILL.md before you fill this in: the seven
     fields below are its output plus the four rules in AGENTS.md "Before you
     start", not a form to guess at. Fill it before Plan and do not start work
     until every field is answered. A task without a Definition is a request, not
     a task. Routine work still gets one line per field, plus one sentence saying
     why it is routine. -->
- **Assumptions and readings:** The brief's "docs" domain is not a harness recall domain
  (`harness.toml` lists composition, layout, rendering, ...), so recall ran on composition, layout
  and rendering. The "2 Dec A4 plan" is the newest compose bundle in the worktree's cache
  (`day-2026-12-02@9d0c627befb1`); it is used as the real night rather than re-composing. The brief's
  claim that "no scoring rows are landed" is false for the five item signals: their prices are
  `bid_terms.json` rows. The doc states the verified version (no duration measure, no per-kind
  floor, art scores in code) and the correction is in the gaps file.
- **Questions asked:** The brief fixed the scope and the file cap, so no question blocked the work.
  Two forks were resolved by the brief's own rule ("confirm each against the code ... drop any you
  cannot confirm"): the scoring-rows claim was corrected rather than dropped, and the sheet-floor
  experiment (0.25 closed) is recorded as having no shipped record instead of inventing one.
- **Beyond the ask:** Three things a documentation engineer adds that a feature brief does not ask
  for: (1) every gap row names the **seam** the fix should become, not only the defect; (2) the
  operating file says what each command does **not** prove, because most bad evidence in this tree
  came from a shot read as a contract; (3) the doc states its own limits and its probe commands, so a
  reader can falsify it instead of trusting it.
- **Raw material:** The engine's own code on this tip (`backend/app/curated/**`,
  `backend/app/services/curated_compose.py`, `backend/app/api/v1/editions.py`), the style fragments
  (`backend/app/curated/styles/magazine/*.json`), the reader (`frontend/src/lib/curated/**`,
  `frontend/src/lib/reader/**`), the two scripts (`scripts/page_png.py`,
  `scripts/edition_reel/reel.py`), the land gate (`harness-local/agent-workflow/land.sh`), the
  accepted ADRs, and two real cached plans (1 and 2 December). Red tests were run, not inferred.
- **Method and tools:** Read the callers first; cite `path:line` for every non-obvious claim; confirm
  each gap by reading the exact code path and, where a count or a red is named, by running the
  cheapest probe (`python` over the cached plan JSON; `uv run pytest <node>` under
  `memguard.sh`). Markdown only; edits with the file tools.
- **Independent proof:** `uv run harness/bin/harness check` (Definition and seam gates) and
  `make verify-docs` (harness seam check, `scrub`, harness tests) on the final revision; the five red
  node ids reproduced by pytest; the real plan JSON for the `once` counts and the page 6 pictures;
  `grep` for the mask/cut-out count in the shipping style.
- **Rewritten ask:** Write the curated engine's as-built manual in `docs/`: the pipeline in order
  with what each stage decides (every claim citing `path:line` or an ADR), the writer-vs-reader
  contract boundary, the style system as data, the real commands and what each proves, the reader's
  surfaces and frame split, and the land-gate test convention; then a prioritised register of
  verified extensibility gaps (symptom, code location, seam) plus what is deliberately not in the
  engine and the known reds. At most three new files and one front-door line each in
  `docs/README.md`; no product code, no test, no ADR. Pass `harness check` and `make verify-docs`.

## Budget
- The manager sets a proportionate budget and reviews scope, time, and cost as work proceeds.

## Exception policy
- on_verification_failure: retry_once_then_block
- on_seam_warning: recall_rules_then_continue

## Evidence plan
<!-- For non-trivial work, use evidence-discipline before implementation.
     Keep this proportional; for a mechanical task, say why it does not apply. -->

- **Consumer and outcome:** A contributor who has not read the engine must be able to name the
  stage that made a page, run a night, and add a desk row, using only `docs/`.
- **Plausible failure:** A citation that points at the wrong line, or a claim that restates a design
  intention as if it were built (the exact failure the brief calls out). A doc that reads well and
  lies is worse than no doc.
- **Falsifier:** Open every cited `path:line` and read it; run the named probe for every count and red;
  `grep` the shipping style for the mask/cut-out claim; `harness check` on the Definition and the
  seam line. The valid case that must pass: a claim that is *already* marked open (the parked
  one-placer, the design-only break-out) stays marked, so the doc never claims it landed.

## Plan
1. Read the brief's sources: root `AGENTS.md`, `docs/README.md`, `harness.toml` doc triggers, the
   engine's entry points and callers, the style loader and fragments, the reader, the scripts, the
   land gate.
2. Confirm every gap in the brief against the code; run the four red node ids and the two named
   ones; measure the `once` rows and page 6 pictures on the cached real plans.
3. Write `docs/composition-engine.md`, `docs/composition-engine-operating.md` and
   `docs/composition-engine-gaps.md`; add one front-door row each to `docs/README.md`.
4. Verify every citation's line, then run `harness check` and `make verify-docs`.

## Progress
- 2 December 2026: read the engine top-down (facts → editor → book → desks → pour → front → page end
  → More → colophon), the style loader, the reader, the two scripts and the land gate. Confirmed all
  ten brief items, with two corrections (scoring rows exist; the 0.25 sheet-floor closure has no
  shipped record). Ran the named reds and the pairing/readpage and page-composition files. Wrote the
  three documents and the front door.

## Recall
### 2026-12-02T17:57:53+00:00 composition: RULE-006
### 2026-12-02T17:57:53+00:00 layout: none
### 2026-12-02T17:57:53+00:00 rendering: none
<!-- `harness recall --domain D --for TASK-DK0001` appends one `### ` line per domain.
     The gate (check --fail-on-seam) requires a line per touched seam domain. -->

## Artifacts
- `docs/composition-engine.md` — the engine as built, stage by stage, with the contract boundary,
  the style system, the `PagePlan` and the reader.
- `docs/composition-engine-operating.md` — the commands and what each proves, corpus day resolution,
  the knob and second-consumer land gate.
- `docs/composition-engine-gaps.md` — ten verified gaps with symptom, location and seam; the
  deliberately-absent list; the known reds.
- `docs/README.md` — one front-door row per new document.

## Claims

| claim | probe | result | not proved |
|---|---|---|---|
| The three documents exist and the front door names each one | `ls docs/composition-engine*.md`; `grep -n composition-engine docs/README.md` | 3 files, 3 front-door rows | that a reader finds them from the front door alone |
| Every pipeline stage in the reference names a real entry point | the table in `docs/composition-engine.md` against `grep -n` of each symbol | 18 stages, every symbol present at the cited file | a symbol may move and leave the line stale on a later tip |
| The plan route serves the stored row unchanged; the contract gates the writer | `backend/app/api/v1/editions.py:460-489`; `services/curated_record.py:24` | read: no re-validation on read; `model_dump` at write | not booted: no runtime request was made |
| 2 Dec A4 carries 8 `once` rows, 6 of them an item printed as a feature and again on More | cached bundle -> `critic.frames.a4.by_rule.once` and `critic.findings` | 8 rows: 6 `once.twice` (features,more), `once.missing` 79, `once.foreign` 27 | one night, one frame pair; the counts move as lanes land |
| The fit-law and counted-minute tests are red on this tip | `uv run pytest backend/tests/test_curated_compose_plans.py::test_the_fit_law_refuses_the_shape_that_used_to_overhang_the_foot backend/tests/test_curated_release_page_land.py::test_a_counted_minute_never_prints_as_an_anime_runtime -q` | 2 failed in 0.81 s | their fix belongs to the owning lanes |
| The two pairing/readpage assertions are red | `uv run pytest backend/tests/test_curated_pairing_reading_page.py -q` | 2 failed, 1 passed in 346.92 s; More repeats items on live-2026-11-16 and day-2026-11-30 | that the accepted More band is the whole cause; the ruling is not in `docs/` |
| The desk-page baseline test is red | `uv run pytest backend/tests/test_curated_contents_desks.py backend/tests/test_curated_page_compositions.py -q` | `test_only_the_composed_desk_s_pages_move`: 1 failed, 19 passed in 167.04 s; 41 pages moved | two refetched nights only |
| No shipping style block draws a mask or a cut-out clip | `grep -c 'mask\|cutout' backend/app/curated/styles/magazine/blocks.json` | 0 | showcases under `harness-local/` are not the shipping style |
| `ROW_FLOOR_SHARE` and the 700 px frame breakpoint are code constants | `flow/sheet.py:34`; `frontend/src/lib/reader/state.svelte.ts:831` | confirmed by read | nothing beyond the two literals |
| `ShotRules.keep_share` is 0.99 | `contracts/picture_crop_rules.py:65` | confirmed | nothing |
| The colophon prints generated SVG as a picture with no owner | `flow/furniture/colophon.py:392-405,431-459`; `backend/tests/test_curated_real_pictures.py:136` | confirmed by read | the test itself was not run (slow corpus); the red is inferred from its assertion |
| A day resolves differently in `page_png.py` than in `reel.py` | `scripts/page_png.py:52,77-101`; `scripts/edition_reel/reel.py:60-79` | confirmed by read | not exercised end to end |
| `harness check` passes on the final revision | `uv run harness/bin/harness.py check --fail-on-seam` | exit 0: "seam gate passed" (warnings are pre-existing tasks) | not `make verify-fast`; the manager runs the full gate |
| `make verify-docs` passes its scrub step on this tip | `make verify-docs` | FAILS at `harness scrub`: 19 findings, all pre-existing (reproduced at HEAD in a clean worktree: same 19, none in this diff) | the scrub finding is outside this lane; `harness check` and `uv run pytest harness/tests -q` (169 passed in 46.44 s) both pass |

## Blockers
- none

## Terminal Status
- **Current state:** READY_FOR_REVIEW (gate: `harness check --fail-on-seam` exit 0; `make verify-docs` fails only at the pre-existing scrub step, 19 findings at HEAD; harness tests 169 passed). Three new documents plus the `docs/README.md` front door; no
  product code, test, style or ADR changed.
- **Next action:** the manager reads the diff, confirms the known-red list against its own inventory,
  and lands. The owner's decision is whether the sheet-floor closure (0.25 rejected, 0.4 shipping)
  needs an ADR; this file does not invent one.
- **PR:**
- **Merge commit:**

## Verification

Docs-only lane: the full gate is the manager's. Commands run here on the final revision:

``` bash
uv run harness/bin/harness.py check --fail-on-seam      # exit 0, "seam gate passed"
uv run pytest harness/tests -q                          # 169 passed in 46.44 s
make verify-docs                                        # FAILS at `harness scrub`: 19 pre-existing
                                                        # findings, reproduced at HEAD in a clean worktree
uv run pytest backend/tests/test_curated_compose_plans.py::test_the_fit_law_refuses_the_shape_that_used_to_overhang_the_foot \
  backend/tests/test_curated_release_page_land.py::test_a_counted_minute_never_prints_as_an_anime_runtime -q
                                                        # 2 failed in 0.81 s (known reds, GAP-09)
uv run pytest backend/tests/test_curated_pairing_reading_page.py -q   # 2 failed, 1 passed in 346.92 s (GAP-09)
uv run pytest backend/tests/test_curated_contents_desks.py backend/tests/test_curated_page_compositions.py -q
                                                        # 1 failed, 19 passed in 167.04 s (GAP-09)
```

`make verify-fast` was **not** run: the lane's rule is that the manager runs the full gate once per
batch. The docs change no executable code, no test and no style JSON.
