---
id: TASK-DK0188
title: "Build an edition composition workbench"
owner: "Dhruv Khatod"
branch: ""
base: "4fb9574ab96bc8c303e7dce02e12aa938272e0c9"        # HEAD sha at task creation; the gate diffs base..HEAD
status: DONE
subproject: "composition"        # foundation | ingestion | composition | layout | onboarding
depends_on: []        # e.g. ["TASK-041"]
created: "2026-11-08"
updated: "2026-11-11"
---

## Goal

Enable repeatable local comparison of genuinely different edition composition approaches using the same synthetic or authorized private source material. The owner can visually inspect complete output sequences and see what was preserved, omitted, or simulated.

## Non-goals

Do not publish editions, change archived editions, add reader-facing settings, expose private source content, or impose the current grid or visual vocabulary on experimental approaches. The workbench itself does not implement the production design overhaul.

## Definition
<!-- Read .agents/skills/be-ambitious/SKILL.md before you fill this in: the seven
     fields below are its output plus the four rules in AGENTS.md "Before you
     start", not a form to guess at. Fill it before Plan and do not start work
     until every field is answered. A task without a Definition is a request, not
     a task. Routine work still gets one line per field, plus one sentence saying
     why it is routine. -->
- **Assumptions and readings:** The owner requests a tool for exploring an expressive composition overhaul, not another fixed three-column mockup. Preserve article fidelity and privacy, not the current aesthetic or geometry. A workbench run may be a simulation or production-rendered baseline, but must label the distinction.
- **Questions asked:** Owner selected a first version with both a reusable multi-source synthetic corpus and an optional private local-content path; no publishing. Align on scope and design before implementing because composition interfaces, privacy, and visual output are seams.
- **Beyond the ask:** Make inputs reproducible, explore multi-source sections and edge cases, make omissions and errors visible, and enable owner review of whole editions, not just attractive covers.
- **Raw material:** Existing `harness-local/experiments/editorial-layout/` and `embeddinggemma/` tools; current composer and production reader; `docs/editorial-direction.md`, `docs/paper-page-design.md`, existing authoring contracts, and source-safe synthetic fixtures.
- **Method and tools:** Inspect reusable tools and callers, compare workbench designs, propose a narrow local architecture and privacy model, obtain owner alignment, then use tests and real-browser checks before claiming completion.
- **Independent proof:** Re-run the same labeled inputs and compare outputs, verify synthetic corpus diversity and private fixture handling, test visible failures and block coverage, visually inspect multiple edition sequences, and request owner review.
- **Rewritten ask:** Build an edition laboratory that lets the owner test and visually compare substantially different composition algorithms against identical varied synthetic or authorized local source material, with honest evidence and no publishing.

## Budget
- max_attempts: 3
- max_duration: 4h
- max_tool_calls: 50

## Exception policy
- on_verification_failure: retry_once_then_block
- on_seam_warning: recall_rules_then_continue
- on_budget_exhausted: block_with_incomplete_list

## Plan
1. Inspect existing workbench candidates, composition/reader interfaces, fixture formats, and seam boundaries.
2. Compare viable local architectures and privacy approaches; align on a specific first-version plan.
3. Build and test the agreed workbench; verify actual whole-edition comparisons and document limitations.

## Progress
- 2026-11-08: Owner clarified that composition is an expressive overhaul and selected both synthetic multi-source fixtures and an optional private local-content path for the workbench.
- Existing local experiments are ignored by Git and contain one-off, hardcoded fixture exports and temporary rendering servers; they are useful raw material, not a durable workbench. `backend/tests/looks_fixture.py` and `compose_fixtures.py` contain synthetic test scaffolding, but not an editorially varied visual corpus. The existing `place()` entry point is a deterministic layout solve on already assigned blocks, not the full selection and ranking pipeline. Label that scope explicitly when it serves as a baseline.
- Proposed first version: a tracked local-only workbench with a versioned synthetic multi-source scenario, an explicit opt-in private JSON input in ignored local storage, a labeled existing-composer baseline, and one genuinely different input-driven experimental composition approach. Generate local artifacts with source/section counts, block coverage and failure diagnostics; provide a browser gallery for page-sequence and side-by-side review. Include no production database writes, browser-facing app route, automatic real-account reads, or remote services. Default to synthetic content and local-only serving.
- Owner approved this concrete first-version architecture. Preserve TASK-DK0186's accepted correction and known parallel TASK-DK0183 gate failure; do not claim the workbench proves the production overhaul.
- Built `scripts/composition_workbench/`: strict scenario validation, a declared text metric, two registered experiments, a run record and 29 tests. Committed corpus `scenarios/harbour-issue.json`: 12 fictional stories, 7 mastheads, 3 sections, wide and portrait plates, a banner that must not become a plate, an item with no picture, a heading-rich story, a quote and a list.
- Owner challenged the architecture: a Python renderer duplicates the paper. Agreed and changed it. Python now composes and checks; it emits edition documents in the shape the API returns, and the **real reader** draws them through a dev-only route (`frontend/src/routes/workbench/`), using `Reader.svelte` and `PlacedSheet.svelte`. The standalone HTML gallery is demoted to `--html-fallback` and is not the review surface.
- Integration findings: placements must carry the authored `block_key` or the page derives the wrong role (a lead printed as a 22px story); `section:position` must be unique or the reader throws `each_key_duplicate`; the reader loads pictures only over http(s), so synthetic art is written as SVG and served by a dev-only art route.
- The dashboard measures what the production renderer drew and reports overflow per page. The first measurement caught the experiment over-filling pages (A3 at 1834px in a 1123px sheet); after calibrating the declared capacities against the composer's measurement, all 9 pages fit.
- `dispatch` is the ambitious control: a paired headline-and-plate opening, a type-led opening when no usable picture exists, a support band, and continuations that alternate dense and calm pages. `production-solver` allows ceiling losses and reports each cut as the exact source-block range it left out (ADR-0051).
- Workbench tests: 29 passed. `svelte-check`: 0 errors. `make verify-fast`: ruff, import-linter, 1241 backend and harness tests and svelte-check pass; pyrefly still stops on TASK-DK0183's in-progress `page_limit` signature.

## Recall
### 2026-11-08T04:29:52+00:00 composition: RULE-006, INBOX, INBOX, INBOX, INBOX
<!-- `harness recall --domain D --for TASK-DK0001` appends one `### ` line per domain.
     The gate (check --fail-on-seam) requires a line per touched seam domain. -->

## Artifacts
- `scripts/composition_workbench/` (workbench, scenarios, experiments, tests, README)
- `frontend/src/routes/workbench/` (dev-only dashboard plus the synthetic-art route)
- `Makefile`: `workbench`, `workbench-test`, `workbench-serve`
- `pyproject.toml`: test-file lint exceptions for the workbench suite
- `.gitignore`: workbench output and private fixture directories

## Claims
<!-- Structured, verifiable assertions. Fill in at terminal status.
     Kinds: command_ran | file_exists | gate_passed | criterion_met -->
- kind: command_ran
  command: make workbench-test
  result: pass (29 tests)
- kind: criterion_met
  criterion: Compare genuinely different approaches on identical material with visible preservation evidence
  evidence: production-solver 11 pages and dispatch 9 pages on the same 12-story, 7-source synthetic corpus; both pass block-coverage, omission and page-numbering checks; the dashboard reports the production renderer's own page measurements
- kind: criterion_met
  criterion: Owner can visually inspect complete output sequences in the real reader
  evidence: `/workbench` renders experiment editions with `Reader.svelte`; the lead prints at 38px with its plate, briefs at 13px, and all 9 sheets measure 1123px
- kind: criterion_met
  criterion: Private local content stays local
  evidence: converted in memory, output written with mode 600 to an ignored directory, no edition or database write
- kind: command_ran
  command: make verify-fast
  result: pass — ruff, pyrefly, import-linter, 1241 backend and harness tests, svelte-check

## Blockers
- none; the gate passes on the final revision (`make verify-fast`, 2026-11-08).

## Terminal Status
- **Current state:** Built, tested and inspected. The shared gate now passes:
  the stale uncommitted `page_limit=1` call in `test_composition_layout.py` was
  removed (ADR-0062 replaced that call; the successor test asserts the refusal).
  TASK-DK0189 then found and fixed three fidelity bugs in this workbench — the
  58-row page, the missing `display.runs` and the missing `display.brief` — and
  gave it regions and page fill.
- **Next action:** Review the gallery with the owner, then iterate on expressive treatments by adding scenarios and experiments.
- **PR:** none
- **Merge commit:** none

## Verification

``` bash
make verify-fast
```
- **PR:** https://github.com/dkhatod/thedailytea/pull/101
