---
id: TASK-DK0143
title: "Match approved desk design"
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

Make the production Editor’s Desk match the approved mockup across desktop and mobile while retaining real draft data and accessible controls.

## Non-goals

Do not replace the real proof with fake articles or change persisted settings semantics.

## Definition
<!-- The agent fills this at creation, before Plan, and does not start work
     until all five are answered. A task without a Definition is a request,
     not a task. -->
- **Beyond the ask:** Preserve keyboard access, no-JavaScript saving, responsive layouts, draft state and reliable selection while matching the study.
- **Raw material:** `docs/mockups/settings/paper-desk-study.html`, actual production components, matched-viewport browser screenshots and existing tests.
- **Method and tools:** Compare the mockup to live rendering, adjust scoped design tokens and components, use real composition data and test interactions.
- **Independent proof:** Matched screenshots, frontend automated tests, and the full verification gate.
- **Rewritten ask:** Copy the mockup's middle paper preview UI, left sidebar, right sidebar fonts/layout, and colors; make page setup a personalized surface like delivery rather than a gear dropdown. Retain real draft data.
- **Owner confirmation:** Owner explicitly chose mockup fidelity and a personalized page setup after seeing the visual review.

## Budget
- max_attempts: 3
- max_duration: 4h
- max_tool_calls: 50

## Exception policy
- on_verification_failure: retry_once_then_block
- on_seam_warning: recall_rules_then_continue
- on_budget_exhausted: block_with_incomplete_list

## Plan
1. Inspect the preview, outline, utility panels, existing callers, and mockup.
2. Implement scoped colors and faithful responsive controls while preserving semantics.
3. Compare screenshots, test, document, and run the full gate.

## Progress
- 2026-11-06: Owner confirmed matching the approved mockup and replacing the page setup dropdown.
- 2026-11-06: Added scoped study palette, compact rail, initial selection, collapsed folio groups, larger real preview, centered native dialogs and a page-setup illustration. Added a preview-block disclosure fix.
- 2026-11-06: New fidelity tests pass, as does no-JavaScript saving. Existing settings browser suite has 28 failures out of 46; many expect prior region roles and always-open controls, but each must be reviewed for regressions. Mockup typography and proof fidelity still need review.

## Recall
### 2026-11-06T15:50:49+00:00 frontend: RULE-010, RULE-009, INBOX, INBOX, INBOX
<!-- `harness recall --domain D --for TASK-DK0001` appends one `### ` line per domain.
     The gate (check --fail-on-seam) requires a line per touched seam domain. -->

## Artifacts
- `frontend/src/lib/settings/desk.css`, `SettingsSurface.svelte`, `PaperOutline.svelte`, `DrawnPreview.svelte`, and `frontend/src/routes/papers/settings.fidelity.e2e.ts`.

## Claims
<!-- Structured, verifiable assertions. Fill in at terminal status.
     Kinds: command_ran | file_exists | gate_passed | criterion_met -->
- kind: command_ran
  command: cd frontend && npm run check
  result: 0 errors, 0 warnings.
- kind: command_ran
  command: cd frontend && npx vitest run
  result: 115 files and 1,123 tests passed.
- kind: command_ran
  command: cd frontend && TDT_WORKERS=2 npx playwright test src/routes/papers/settings.fidelity.e2e.ts --reporter=line --timeout=10000
  result: 3 passed, covering selected folio, native dialogs, and mobile delivery label.
- kind: command_ran
  command: cd frontend && TDT_WORKERS=2 npx playwright test src/routes/papers/settings.save.e2e.ts --grep 'without JavaScript' --reporter=line --timeout=15000
  result: 1 passed.
- kind: command_ran
  command: cd frontend && TDT_WORKERS=3 npx playwright test src/routes/papers/settings.workspace.e2e.ts src/routes/papers/settings.layout.e2e.ts src/routes/papers/settings.save.e2e.ts src/routes/papers/settings.outline.e2e.ts src/routes/papers/settings.entry.e2e.ts src/routes/papers/settings.copy.e2e.ts src/routes/sources/tags.e2e.ts --reporter=line
  result: 18 passed, 28 failed; needs investigation and updated test expectations. The full gate has not run.

## Blockers
- Existing browser regression tests fail after intentional interaction changes; separate stale assertions from genuine defects and rerun them.
- Mockup fonts are Newsreader and DM Sans; they are not currently installed or self-hosted. The live proof still differs materially from the illustrative mockup, and must not be faked.
- Full verification has not run on this revision.

## Terminal Status
- **Current state:** Implementation is partial and not ready for review. Focused tests pass, but the existing browser suite fails.
- **Next action:** Resolve browser regressions and update assertions, finish font and live-proof fidelity, compare mobile and desktop again, then run the full gate.
- **PR:**
- **Merge commit:**

## Verification

``` bash
make verify-fast
```

## Abandoned
Abandoned 2026-11-15: expired composition direction (docs/README.md).
