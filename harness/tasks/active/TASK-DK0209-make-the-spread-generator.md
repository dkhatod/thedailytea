---
id: TASK-DK0209
title: "make the spread generator account for a whole edition"
owner: "Dhruv Khatod"
branch: ""
base: "c41aaa044247fb4656c84fe685a48e1e64ef8d49"        # HEAD sha at task creation; the gate diffs base..HEAD
status: READY_FOR_REVIEW
subproject: "composition"        # foundation | ingestion | composition | layout | onboarding
depends_on: []        # e.g. ["TASK-041"]
created: "2026-11-09"
updated: "2026-11-09"
---

## Goal

The Spread generator prints a complete edition, not five excerpt pages: every text block of
every story prints exactly once and in order, at A4 and at phone size, and a generated ledger
proves it. A composition that loses or repeats material refuses to resolve.

## Non-goals

No reader change, no page-model decision, no ADR, no settings. The workbench editions stay a
studio artifact. No mid-block (sentence) splitting — that is named as the next limit.

## Definition

- **Assumptions and readings:** "close these content-accounting gaps before proposing a
  reader port" reads as: the generator must account for its material before anything is ported.
  The alternative reading — keep the five-page study and label it as such — is rejected
  because the owner's next question is which page model the reader needs, and an excerpt
  cannot answer it. Chosen: make the composition complete first, and narrow every architecture
  claim in the same pass.
- **Questions asked:** none needed — the review listed six defects with sources, so the ask
  was specific. The one judgement made alone: a picture that will not fit steps down before
  text leaves the page, so a gesture survives at a smaller size.
- **Beyond the ask:** the ledger is not a test that can be skipped; it runs inside `resolve()`
  and raises. Every reason in the plan is now produced by the pass that drew the page, so a
  skipped move cannot leave a reason behind (the review found `plates-most-pictured` false on
  the frozen corpus; it now measures and picks the story with the most pictures).
- **Raw material:** `scripts/composition_workbench/plan.py`, the review's six defect reports
  with line numbers, `harness-local/review/plan-a4.json` / `plan-phone.json` (the saved plans
  whose phone opening printed blocks 0-1 then started at 4), the frozen ten-story corpus, and
  `docs/spread-plan.md`.
- **Method and tools:** accounting before aesthetics — `paginate()` consumes every block and
  creates continuations, `fit()` shrinks one page or grows one page per measurement,
  `measure-study.mjs` gained a foot-rule and a loaded-image check, and every claim about the
  same-ness of plans was rewritten as "one intent, format-specific composition".
- **Independent proof:** `measure-study.mjs` in Chrome measures every sheet against its own
  foot rule, its sheet edge, its column boxes and its pictures' natural ratio; the ledger is
  generated from the pages that printed and is asserted complete for both formats (48 A4
  pages, 94 phone pages, 338/338 blocks, 0 sheets over). Poisoning one page's printed range
  makes the ledger report the missing block, which a test checks.
- **Rewritten ask:** make the generator paginate instead of trim: carry trimmed blocks to a
  new page, split intent from composition, generate reasons from what was drawn, page the
  contents without truncation, print list blocks, measure against the foot rule and loaded
  images, and prove the whole edition with a ledger before anyone talks about the reader.

## Claims

- The provenance hash covers the format geometry, every page's ranges **and every move with
  its parameters**; changing a display scale or a margin changes the hash (tests).
- The colour field's candidate is chosen from fieldable material, and `placed` records
  whether composition drew the gesture; an intent never promises a field it cannot place.
- The gallery's ledger table is generated from the artifacts by `plan_gallery.py`, which
  refuses a folio the edition does not have; the comparison section is filled from that run.
- Measurement matches **exact folios, unique**, and carries a digest of the rendered file;
  `status` is `clean` / `unresolved` / `unmeasured`, so an empty report cannot read as clean.
- `--contents front|back|none` generates the three sequences; lead-first + index-at-back is a
  real navigation surface, not a loss of discoverability.
- `plan_recipe.py` turns a preset plus five knobs into the same `Intent` the composer reads:
  lead budget, briefs pointers, picture policy, section order, voice. A budget the material
  cannot meet is a structured reason (`briefs-underfilled`). A brief prints no story block, so
  the ledger is unaffected, and its pointer equals the story's actual first folio (tested).

- `resolve()` raises when a block is missing, repeated, or **out of order**; both formats
  resolve complete (338/338 blocks, A4 50 pages, phone 95 pages).
- The colour field prints a **whole block or nothing**: the paginator moves the page break to
  a fieldable block, and a story with none gets no field. No fragment is certified as a block.
- Pictures are tracked by **occurrence index**, and a repeated identity (the same asset behind
  a Substack resize prefix) is recognised with `directions.image_identity()`. A repeated picture
  prints once; the ledger reports the unprinted occurrence instead of claiming it.
- Contents pages list every story with its page, paginated by rows, and drop the deck line on
  a narrow sheet so the list is not split for no reason.
- Reasons come from the render pass; `strip-on-most-pictured` is true on the frozen corpus.
- At the round limit the final revision is rendered and measured again, and the artifact
  carries `unresolved`; `python -m composition_workbench.plan ... --measure` exits non-zero.
- `provenance.edition_hash` is stable across resolves and changes with the material.
- Both sequences are generated: contents first (`plan-a4.html`) and lead first
  (`plan-a4-direct.html`); the choice is the owner's, not assumed.

## Artifacts

- `scripts/composition_workbench/plan_format.py` — `Format`, `FORMATS`, `caps_for`
- `scripts/composition_workbench/plan_moves.py` — material, `FIELD_LIMIT`, the gestures
- `scripts/composition_workbench/plan_render.py` — page drawing, emission-order recording
- `scripts/composition_workbench/plan_compose.py` — intent, pagination, ledger, `resolve`
- `scripts/composition_workbench/plan_fit.py` — shrink/grow, `unresolved`, browser measure
- `scripts/composition_workbench/plan.py` — CLI, re-exports, `edition_hash`, `story_digest`
- `scripts/composition_workbench/measure-study.mjs` — foot rule, unloaded pictures
- `scripts/composition_workbench/tests/test_plan.py` — 30 tests, including four regressions
  for the review's findings (field truncation, order, duplicate URL, round limit)
- `docs/spread-plan.md` — retractions, the four fixes, the module split, provenance and its
  limit, the open sequence decision
- `scripts/composition_workbench/plan_gallery.py` — the ledger table, built from artifacts
- `scripts/composition_workbench/plan_recipe.py` — presets, knobs, budget reasons
- `harness-local/review/recipe-a4-digest.html`, `recipe-phone.html`, `recipe-a4-briefs.html`
- `harness-local/review/plan-a4.html`, `plan-a4-lead.html`, `plan-a4-none.html`,
  `plan-phone.html`, `plan-phone-lead.html`, `plan-phone-none.html`, their JSON artifacts, and
  `index.html` with the generated ledger table and all three sequences

## Blockers

The shared `make verify-fast` is red on **unrelated, uncommitted work from a concurrent plugin
refactor** in this worktree: `backend/app/plugins/recipe.py` is untracked but imported by
`backend/tests/test_plugin_web_recipe.py`, and pyrefly reports 11 errors across
`test_plugin_web_recipe.py` and `test_plugins_sdk.py`. None of those files are part of this
task. Verified on this revision instead: `ruff check scripts/composition_workbench/` clean,
`pytest scripts/composition_workbench/tests` 335 passed, `pyrefly` 0 errors on the six
`plan_*` modules, and the six generated editions complete, measured and hashed. Two questions are the owner's: contents first or lead first, and the picture policy
(62 of 73 pictures do not print; the code is an inventory label, not evidence per picture).

## Terminal Status

READY_FOR_REVIEW
