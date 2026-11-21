---
id: TASK-DK0443
title: "Investigate curated sheet headline accessibility"
owner: "Dhruv Khatod"
branch: ""
base: "e9bf68e990be6b0124e539322d0868b6530e3add"        # HEAD sha at task creation; the gate diffs base..HEAD
status: BLOCKED
subproject: ""        # foundation | ingestion | composition | layout | onboarding
depends_on: []        # e.g. ["TASK-041"]
created: "2026-11-20"
updated: "2026-11-20"
---

## Goal
Determine whether the navigated sheet contains article headlines and whether its controls are accessible.

## Non-goals
Do not change backend code or expose private item content.

## Definition
- **Assumptions and readings:** A missing button alone does not establish a defect; inspect the exact page plan and renderer.
- **Questions asked:** None needed; the request specifies safe conditional reproduction and repair.
- **Beyond the ask:** Separate missing content from missing semantics and record evidence limits.
- **Raw material:** The private DK0441 browser scripts, fixture, page plans, and renderer source.
- **Method and tools:** Inspect private data with aggregate-only output; reproduce only if safe and necessary.
- **Independent proof:** Link the persisted plan to the actual navigation target and rendered control conditions.
- **Rewritten ask:** Determine whether the browser observation indicates an accessibility defect; test and repair only if confirmed.

## Budget
- The manager sets a proportionate budget and reviews scope, time, and cost as work proceeds.

## Exception policy
- on_verification_failure: retry_once_then_block
- on_seam_warning: recall_rules_then_continue

## Evidence plan
<!-- For non-trivial work, use evidence-discipline before implementation.
     Keep this proportional; for a mechanical task, say why it does not apply. -->

- **Consumer and outcome:** Keyboard readers need an operable article headline on the active sheet.
- **Plausible failure:** A zero button count may reflect an empty page or a control omitted on a populated page.
- **Falsifier:** Compare the navigated page plan with the probe selector and renderer; a populated active page must expose controls.

## Plan
1. Inspect probe and fixture structure without disclosing content.
2. Trace navigated page and control rendering.
3. Reproduce or repair only if needed and safe; record limitations.

## Progress
- 2026-11-20: Inspected the original browser probe, the exact persisted phone plan in an owned stopped-database copy, and the matching snapshot renderer and navigation. No article-headline control defect was established on the navigated contents page. No source code was changed. The copy is stopped and preserved.

## Recall
### 2026-11-20T03:58:29+00:00 composition: RULE-006, INBOX, INBOX, INBOX, INBOX
<!-- `harness recall --domain D --for TASK-DK0001` appends one `### ` line per domain.
     The gate (check --fail-on-seam) requires a line per touched seam domain. -->

## Artifacts
- Original private evidence: `/tmp/tdt-dk0441-browser-97SDEsjc/`, including `src/frontend/browser-proof.mjs` and `browser3.log`.
- Owned stopped database copy: path in `/tmp/dk0443-owned-path`. No private text was printed.

## Claims
<!-- One row per claim. Every row needs a probe and a result. `not proved` is mandatory, even
     if it says "nothing beyond this row" - a claim without its negative is the defect this
     column exists to stop. `make audit-tasks` checks this file and every other.
     Legacy files still use the structured `- kind:` list below; both shapes are accepted. -->

| claim | probe | result | not proved |
|---|---|---|---|
| The browser saw seven headline controls before ArrowRight and none after it. | `/tmp/tdt-dk0441-browser-97SDEsjc/browser3.log` and `src/frontend/browser-proof.mjs` | Seven on the first sheet before; zero on all five mounted sheets after; current-page label changed. | The probe did not record the before and after page keys or establish visual focus. |
| The phone fixture contents page does not contain item-associated article headlines. | Read `edition_page_plans.page_plan` for the fixture edition and `frame_id=phone` from a stopped-database copy with aggregate-only Python and SQL. | P1 has seven item-associated heading primitives; P2 is contents with zero item-associated primitives, zero blocks, and one non-item heading. No P2 text primitive exactly matches a P1 item heading. | Exact-text comparison cannot recognize every possible paraphrase; item association and plan role are the stronger evidence. |
| The observed navigation is consistent with P1 to P2, so the zero count alone does not establish a defect. | Original probe viewport and input; snapshot `settings.ts`, `input.ts`, `commands/navigate.ts`, `desk.ts`, `readerModel.ts`, `curated/reader.ts`, `SheetGallery.svelte`, `Sheet.svelte`, `Page.svelte`, `Primitive.svelte`; fixture `reader_prefs` query. | New browser context at width 390 uses the single-page default with no saved fixture preferences; P1 is the only phone plan page with seven item headings. ArrowRight advances one page; controls require an active sheet, an item ID, and a heading role. | The original log does not name the target key. This is a source-and-fixture inference, not a separately recorded browser page identity or a screen-reader audit. |
| The original resources were not changed. | Read-only original artifact inspection; `pg_ctl` start and stop on the copied database; `memory_pressure` and `sysctl vm.swapusage` after stop. | The owned database copy stopped; free memory 58%, swap used 7838.75 MiB. No browser or shared service was launched. | Resource samples do not prove the absence of transient pressure; the copy itself was modified by Postgres. |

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
- `make verify-docs` via the task gate failed because unrelated TASK-DK0414 has an unanswered Definition. The gate did not change task status. The original browser log lacks explicit page identities.

## Terminal Status
- **Current state:** Investigation complete; no confirmed defect on the inferred navigated contents page.
- **Next action:** Future probes should record before and after page keys and item-associated headline counts.
- **PR:** none.
- **Merge commit:** none.

## Verification

No executable code changed. The evidence uses the original browser log, source trace, and a copied fixture query. `uv run harness/bin/harness.py task update TASK-DK0443 --status READY_FOR_REVIEW --docs-only` failed in `make verify-docs` on unrelated TASK-DK0414 Definition; the gate did not change status.
