---
id: TASK-DK0448
title: "Split oversized curated modules"
owner: "Dhruv Khatod"
branch: ""
base: "e9bf68e990be6b0124e539322d0868b6530e3add"        # HEAD sha at task creation; the gate diffs base..HEAD
status: READY_FOR_REVIEW
subproject: "composition"        # foundation | ingestion | composition | layout | onboarding
depends_on: ["TASK-DK0426"]        # e.g. ["TASK-041"]
created: "2026-11-21"
updated: "2026-11-22"
---

## Goal

`flow/sections.py` (983), `facts/body.py` (975) and `flow/blocks.py` (795) each split along one responsibility into modules under the ceiling, with no behaviour change: the unchanged curated test suite and byte-identical composed plans for every corpus day prove the move.

## Non-goals

No new behaviour, no renames of public contract fields, no rebaseline.

## Definition

- **Assumptions and readings:** AGENTS.md rule 3: split before you grow. r11 extends exactly these files (breaks, previews, cleanup).
- **Questions asked:** None needed — the repo rule decides; the split lines are named in the Plan for review.
- **Beyond the ask:** Collapse duplicates exposed by the move into one helper (rule 4) and leave each module a narrow typed interface for the later tasks.
- **Raw material:** The three files, their callers (`rg` the imported names), import-linter contracts, and the corpus plans.
- **Method and tools:** Move code, then diff composed plans of every corpus day and frame before/after; run `make check-sizes`.
- **Independent proof:** Byte-identical plan JSON before and after for all corpus days and both frames, and the unchanged test suite.
- **Rewritten ask:** Split the three oversized curated modules along their responsibilities, proving with identical plans that nothing changed.

Spec: `docs/adr/0088-amendment-10-the-edited-paper.md`. Plan and order: `harness-local/agent-workflow/r11-edited-paper-plan.md`.

## Budget
- The manager sets a proportionate budget and reviews scope, time, and cost as work proceeds.

## Exception policy
- on_verification_failure: retry_once_then_block
- on_seam_warning: recall_rules_then_continue

## Evidence plan

- **Consumer and outcome:** The r11 tasks that extend facts and flow.
- **Plausible failure:** A move changes import order or a default and silently changes one corpus day.
- **Falsifier:** A JSON diff of every corpus day's plan in A4 and phone before and after the split is empty.

## Plan

1. Wait for the r10 checkpoint commit (DK0426) so the base is stable.
2. Propose split lines: body.py → chrome/cleanup vs deck/lede vs structure; sections.py → preview/body slicing vs section assembly; blocks.py → by block kind.
3. Move, diff plans, run `make check-sizes` and verify-fast.

## Progress

- 2026-11-21: Created from the r11 edited-paper plan after the r10 draft review. Not started.
- 2026-11-22: Split lane extracted 7 modules (byte-identical plans). OakNova finished the interrupted `comparable_words` rename, removed 45 duplicate definitions left in `body.py`, re-proved byte identity and ran the gates in a clean worktree. Lesson captured (bf84303c).

## Recall
### 2026-11-21T22:39:05+00:00 composition: RULE-006, INBOX, INBOX, INBOX, INBOX
<!-- `harness recall --domain D --for TASK-DK0001` appends one `### ` line per domain.
     The gate (check --fail-on-seam) requires a line per touched seam domain. -->

## Artifacts

- `docs/adr/0088-amendment-10-the-edited-paper.md`
- `harness-local/agent-workflow/r11-edited-paper-plan.md`
- `harness-local/agent-workflow/evidence/r11-split/` (snapshot scripts, before/after hashes, handoff)
- New modules: `facts/body_chrome.py`, `facts/body_summary.py`, `flow/block_layout.py`, `flow/desk_words.py`, `flow/preview_cut.py`, `flow/section_exhibits.py`, `flow/section_types.py`

## Claims
<!-- One row per claim. Every row needs a probe and a result. `not proved` is mandatory, even
     if it says "nothing beyond this row" - a claim without its negative is the defect this
     column exists to stop. `make audit-tasks` checks this file and every other.
     Legacy files still use the structured `- kind:` list below; both shapes are accepted. -->

| claim | probe | result | not proved |
|---|---|---|---|
| The split changes no printed plan | `snapshot.py` + `fixtures.py` in `evidence/r11-split/`, run on the final tree, SHA-256 vs `before/`, `fixture-before/` | 36/36 corpus files (72 plans: 18 days x 2 Looks x 2 frames) and 16/16 fixture files (32 plans) identical | Plans outside the corpus and fixtures; rendering |
| Each of sections, body and blocks now has one job and is under the 700-line ceiling | `wc -l`; AST name comparison between each old module and its new modules | sections 668, body 523, blocks 526; no top-level name shared between an old module and its extractions | Cohesion inside `sections.py` beyond the moved helpers |
| No duplicate definitions remain | AST compare of `body.py` vs `body_chrome.py`/`body_summary.py` | The Split lane had left 45 identical duplicates in `body.py`; OakNova removed them (975 -> 523 lines) | - |
| Fast gate passes | `make verify-fast` in a clean worktree (HEAD + this diff, no other lanes' files), isolated Postgres | ruff, pyrefly 0 errors, lint-imports 13 kept, check_sizes pass, 3003 passed / 9 skipped / 11 xfailed; svelte-check 0 errors in the main tree (frontend unchanged; the worktree's symlinked node_modules lacked generated `$types`) | - |
| Slow suite | `pytest backend/tests -m slow -n 3 --dist loadfile -p no:randomly` in the same worktree | 572 passed, 2 failed. Fixed here: `test_edition_plan_api` expected schema "1" since r10's v2 (10/10 pass after). Not fixed: `test_generate_now_db` expects the legacy composer's display units; it predates this split and is filed as a follow-up | `test_generate_now_db` |

<!-- Legacy shape, still accepted:
- kind: command_ran
  command: make verify-fast
  result: pass
- kind: file_exists
  path: backend/app/plugins/rss.py
- kind: criterion_met
  criterion: <text from Goal>
  evidence: <link or command output>
- kind: criterion_not_met
  criterion: <text from Goal>
-->

## Blockers
- none

## Terminal Status
- **Current state:** READY_FOR_REVIEW; three oversized curated modules split with byte-identical plans.
- **Next action:** owner review; follow-up for the stale `test_generate_now_db` slow test.
- **PR:**
- **Merge commit:**

## Verification

``` bash
make verify-fast
```
