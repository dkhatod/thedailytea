---
id: TASK-DK0145
title: "Unify paper desk folio controls"
owner: "Dhruv Khatod"
branch: ""
base: "566c4dff8c68b4677625ee604516b15aaf35108b"        # HEAD sha at task creation; the gate diffs base..HEAD
status: ABANDONED
subproject: "frontend"        # foundation | ingestion | composition | layout | onboarding
depends_on: []        # e.g. ["TASK-041"]
created: "2026-11-06"
updated: "2026-11-06"
---

## Goal

Implement the owner's approved folio study in Svelte: concise unified controls, tags-first and added-source autocomplete, compact anchored delivery/page panels, and reorderable sections and blocks with in-place look changes.

## Non-goals

Do not change composition semantics or replace a block's content type. Do not use example stories for the live proof.

## Definition
<!-- The agent fills this at creation, before Plan, and does not start work
     until all five are answered. A task without a Definition is a request,
     not a task. -->
- **Beyond the ask:** Preserve no-JavaScript saving, keyboard and touch alternatives, draft state, scalable search, and correct selection semantics.
- **Raw material:** `docs/mockups/settings/paper-desk-folio-study.html`, current Svelte settings, accepted ADR-0049, and failing browser tests.
- **Method and tools:** Test-driven changes in narrow components; inspect existing callers; validate Svelte and compare desktop/mobile in browser.
- **Independent proof:** Focused interaction tests and the full repository gate, including Playwright and no-JavaScript coverage.
- **Rewritten ask:** Implement the approved editorial folio in production, with short copy, autocomplete, reorderable blocks and sections, in-place look selection, and compact non-modal dropdown panels.

## Budget
- max_attempts: 3
- max_duration: 4h
- max_tool_calls: 150

## Exception policy
- on_verification_failure: retry_once_then_block
- on_seam_warning: recall_rules_then_continue
- on_budget_exhausted: block_with_incomplete_list

## Plan
1. Inspect existing interactions, callers, search semantics, and failing tests.
2. Add focused tests and implement compact unified folio and anchored panels.
3. Add section and block reordering with accessible alternatives and in-place visual look selection.
4. Review desktop, mobile, keyboard, no-JavaScript, and run the full gate.

## Progress
- 2026-11-06: Owner chose a unified folio, tags before added sources, compact anchored delivery/page panels, handle-and-menu reordering, and in-place changes to a block's look (not its content type). Reset belongs in page setup.
- 2026-11-06: Owner requested matching, polished tag and source autocomplete fields, no tag blurb, and no always-visible source list; search must remain bounded for 100,000 sources. The owner also requested that the remaining controls match the mockup.
- 2026-11-06: Added a shared bounded autocomplete with chips, keyboard selection, stale-response cancellation, pagination, and source tag reasons. Added drag handles and action menus for section and block order. Preserved plain-form source search and saving.
- 2026-11-06: Compared the live workspace and study at 1440px and inspected the live mobile view at 390px. Matched the folio's unboxed quantity choices and shortened copy. Remaining visual differences include the real composed proof's masthead and story geometry, the rail's denser summaries, the folio's editable title and arbitrary page-length field, and some controls not matching the study exactly.
- 2026-11-06: First full gate failed with 439 Playwright cases passed and two stale selectors/assertions. Updated both without dropping the source-coverage assertion. `TDT_WORKERS=3 make verify-full` then passed, including 441 Playwright cases; its output says Docker boot runs in CI, so no local Docker boot is claimed. Rechecked the final desktop folio screenshot.

## Recall
### 2026-11-06T16:47:12+00:00 frontend: RULE-010, RULE-009, INBOX, INBOX, INBOX
<!-- `harness recall --domain D --for TASK-DK0001` appends one `### ` line per domain.
     The gate (check --fail-on-seam) requires a line per touched seam domain. -->

## Artifacts
- `frontend/src/lib/settings/Autocomplete.svelte`
- `frontend/src/lib/settings/SourcePicker.svelte`
- `frontend/src/lib/settings/PaperOutline.svelte`
- `frontend/src/lib/settings/SettingsSurface.svelte`
- `frontend/src/routes/papers/settings.autocomplete.e2e.ts`
- `docs/mockups/settings/paper-desk-folio-study.html`

## Claims
<!-- Structured, verifiable assertions. Fill in at terminal status.
     Kinds: command_ran | file_exists | gate_passed | criterion_met -->
- `command_ran`: `TDT_WORKERS=3 make verify-full` passed on the current code revision; 441 Playwright cases passed. The command states Docker boot runs in CI.
- `criterion_met`: Focused browser tests cover keyboard selection, stale responses, pagination, chips, section and block drag/menu ordering, and the plain-form source search/save path.
- `criterion_met`: Inspected desktop live and study screenshots, plus the live 390px viewport; differences remain.

## Blockers
- Owner review pending. Visual fidelity is improved but not identical to the study; do not claim an exact match.

## Terminal Status
- **Current state:** Full gate passed on the current code revision. Visual review found remaining differences in the real proof, rail, and folio controls; task remains in progress for owner review.
- **Next action:** Review the remaining visual differences with the owner and agree whether to pursue closer fidelity without misrepresenting the composed paper.
- **PR:**
- **Merge commit:**

## Verification

``` bash
TDT_WORKERS=3 make verify-full  # passed; 441 Playwright tests; Docker boot not run locally
```

## Abandoned
Abandoned 2026-11-15: expired composition direction (docs/README.md).
