---
id: TASK-DK0150
title: "Polish paper desk controls"
owner: "Dhruv Khatod"
branch: ""
base: "566c4dff8c68b4677625ee604516b15aaf35108b"        # HEAD sha at task creation; the gate diffs base..HEAD
status: DONE
subproject: "frontend"        # foundation | ingestion | composition | layout | onboarding
depends_on: []        # e.g. ["TASK-041"]
created: "2026-11-06"
updated: "2026-11-11"
---

## Goal

Finish the approved desk polish, and give every route-level back link one shared implementation.

## Non-goals

Do not change composition, saved paper settings, print geometry, or the notebook's own navigation history.

## Definition
<!-- The agent fills this at creation, before Plan, and does not start work
     until all five are answered. A task without a Definition is a request,
     not a task. -->
- **Beyond the ask:** The desk must keep working when a control sits inside an animated disclosure, and the shared back link must keep a screen reader's name clean.
- **Raw material:** Approved folio study, live components, existing browser and render tests, and the actual browser.
- **Method and tools:** Fix the disclosure clip at its cause, extract the back link both surfaces share, delete the legacy anchors, verify with focused browser tests and the full gate.
- **Independent proof:** Browser tests for the source popover and the way back, a render test for the link, Svelte diagnostics, and the full gate.
- **Rewritten ask:** Replace the folio plus/minus indicators with chevrons, add restrained disclosure motion, stop headings from being selectable, make Discard quiet and Page setup outlined. Fix the clipped source suggestions. Replace the settings and notebook back links with one shared component. Remove the "Your sections" heading. Give the whole desk one line and tone system: paper bands for blocks, strong rules between groups, soft rules inside them, and no underline on a field.

## Budget
- max_attempts: 3
- max_duration: 4h
- max_tool_calls: 50

## Exception policy
- on_verification_failure: retry_once_then_block
- on_seam_warning: recall_rules_then_continue
- on_budget_exhausted: block_with_incomplete_list

## Plan
1. Compare the desk with the study; change the indicators, headings, and action styles.
2. Fix the clipped suggestion list where the clip is introduced, not at the popover.
3. Extract `BackLink`, move the notebook's label choice into it, and remove both old anchors.
4. Verify: render test, focused browser suites, Svelte diagnostics, full gate.

## Progress
- Chevrons, non-selectable headings, quiet Discard, and outlined Page setup are in place.
- The source-search browser test timed out twice after disclosure motion was added. Cause: `overflow: clip` on `::details-content`, which keeps the height animation clean, also cut off the suggestion popover.
- Fixed at the cause: `frontend/src/lib/disclosure.ts` lifts the clip while an overlay is open, and the desk stylesheet reacts to the attribute. The previously failing test now passes in about 2 seconds.
- Added `frontend/src/lib/nav/BackLink.svelte`, used by settings (Home) and the notebook (article, paper, or Home). Removed both legacy anchors and the notebook's own warming effect. The arrow is decoration, so the accessible name is the words alone; one notebook test updated for that.
- Verified in the browser: the desk shows the styled back link, the popover is the element under the pointer, and the clip attribute is removed when the popover closes.
- Owner asked to remove the "Your sections" heading, add motion, and make block separation legible. Measured cause: `--pp-edge-2` and `--pp-rule-2` both resolve to `--paper-rule` (`#ccc2af`) inside the desk, so a section rule, a block rule, and a field underline were the same line.
- Added the study's two missing tones to `desk.css`: `--desk-band: #fdfbf3` and `--desk-rule-soft: #ded9cb`, mapped as `--pp-band` and `--pp-rule-3`. Blocks and panels are bands with a 1px gap and no border; group boundaries stay `#ccc2af`; inner rows use `#ded9cb`; field underlines are gone and an editable value answers the pointer with a 5% ink wash; focus keeps a rust outline.
- Motion, under the opportunity gate: editor swap 170ms fade and 6px rise; Discard arrival 140ms; save actions answer on press at 0.985 for 120ms; a new section row fades in over 160ms. Proof zoom and block drag stay untouched because they are direct manipulation. Every animation has a reduced-motion opt-out.
- A block drag test then failed: taller paper blocks put the drop point under the sticky save bar, so the drop landed on the bar. The test now walks the pointer upward by hand after one scroll.

## Recall
### 2026-11-06T20:05:38+00:00 frontend: RULE-010, RULE-009, INBOX, INBOX, INBOX
<!-- `harness recall --domain D --for TASK-DK0001` appends one `### ` line per domain.
     The gate (check --fail-on-seam) requires a line per touched seam domain. -->

## Artifacts
- `frontend/src/lib/settings/SettingsSurface.svelte`
- `frontend/src/lib/settings/desk.css`
- `frontend/src/routes/papers/settings.autocomplete.e2e.ts`
- `frontend/src/lib/settings/Autocomplete.svelte`
- `frontend/src/lib/disclosure.ts`
- `frontend/src/lib/nav/BackLink.svelte`
- `frontend/src/lib/nav/BackLink.render.test.ts`
- `frontend/src/lib/notes/NotebookSurface.svelte`
- `frontend/tests/notebook/responsive.e2e.ts`

## Claims
<!-- Structured, verifiable assertions. Fill in at terminal status.
     Kinds: command_ran | file_exists | gate_passed | criterion_met -->
- kind: command_ran
  command: cd frontend && npx vitest run src/lib/nav/BackLink.render.test.ts
  result: 4 passed
- kind: command_ran
  command: cd frontend && TDT_WORKERS=1 npx playwright test src/routes/papers/settings.workspace.e2e.ts -g 'search keeps a pin'
  result: pass in 2.1s; the same test timed out before the clip fix
- kind: command_ran
  command: cd frontend && TDT_WORKERS=2 npx playwright test src/routes/papers/settings.*.e2e.ts tests/notebook/responsive.e2e.ts tests/notebook/reading.e2e.ts
  result: 82 passed (before the final rename)
- kind: gate_passed
  command: TDT_WORKERS=3 make verify-full
  result: pass (453 Playwright tests; Docker boot and OpenAPI drift delegated to CI)
- kind: command_ran
  command: cd frontend && TDT_WORKERS=2 npx playwright test src/routes/papers/settings.*.e2e.ts
  result: 70 passed after the band and motion changes
- kind: criterion_met
  command: browser measurement of the folio
  result: block gap 1px, block borders 0px, group rule rgb(204,194,175), input underline 0px, block band rgb(253,251,243) on folio rgb(249,247,237)

## Blockers
- none

## Terminal Status
- **Current state:** READY_FOR_REVIEW; full gate passed on the final revision.
- **Next action:** Split the settings desk for reviewability in a follow-up task.
- **PR:**
- **Merge commit:**

## Verification

``` bash
make verify-full
```
- **PR:** https://github.com/dkhatod/thedailytea/pull/101
