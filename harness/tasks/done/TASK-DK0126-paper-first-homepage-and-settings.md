---
id: TASK-DK0126
title: "Paper-first homepage and settings workspace"
owner: "Dhruv Khatod"
branch: ""
base: "566c4dff8c68b4677625ee604516b15aaf35108b"        # HEAD sha at task creation; the gate diffs base..HEAD
status: ABANDONED
subproject: "frontend"        # foundation | ingestion | composition | layout | onboarding
depends_on: []        # e.g. ["TASK-041"]
created: "2026-11-04"
updated: "2026-11-04"
---

## Goal

Make paper settings discoverable from a compact homepage paper cover, then replace the current Svelte settings presentation with the paper-first, sections-first workspace selected by the owner.

## Non-goals

- Do not add a multiple-paper backend, fabricated editions, or new composer settings.
- Do not change saved layout semantics, preview truth, source ownership, or scheduling behavior merely to match a mockup.
- Do not treat the external paper-first study as an approved visual design or a production implementation.

## Definition
<!-- The agent fills this at creation, before Plan, and does not start work
     until all five are answered. A task without a Definition is a request,
     not a task. -->
- **Beyond the ask:** Keep reading and settings accessible for a first-time and daily reader, including keyboard, touch, narrow screens, reduced motion, and recovery from an unsaved or failed change.
- **Raw material:** `frontend/AGENTS.md`; `docs/mockups/homepage/homepage.html` and `docs/mockups/homepage/study-paper-settings.html` (footer comparison); `frontend/src/routes/home/+page.svelte` and its loader; `frontend/src/lib/settings/SettingsSurface.svelte`; `docs/adr/0043-the-paper-settings-surface.md` (proposed); existing settings and homepage e2e tests. The owner's external `tea-paper-first.html` is layout inspiration only: paper left, settings right; do not depend on a local absolute path.
- **Method and tools:** Use `B · Sections first` in `docs/mockups/homepage/study-settings-workspace.html` as the approved starting direction: paper preview on the left, settings on the right, no full navbar, and a clear return to the newsstand. Trace Svelte callers and existing state ownership, reuse actual composer preview and save paths, and follow Svelte and frontend skills. Check applicable seam and ADR triggers before editing production code; ask the owner before changing unspecified behavior or removing capabilities.
- **Independent proof:** Focused Svelte tests and browser e2e demonstrate actual entry, return, date states, existing settings behavior, saving and failure recovery; inspect desktop/mobile and reduced motion. Run `make verify-full` on the final revision for frontend changes.
- **Rewritten ask:** Put a visible paper-settings control in the existing cover footer without making the paper taller; show the most recent edition date instead of a current-day placeholder; preserve reading and implement the selected sections-first paper settings workspace. The homepage Settings control opens the full-page workspace, not a popup; the owner later approved deleting the popup container and its `?paper-settings` deep link entirely (2026-11-04). Favor the mockup's visual design and direct labels such as “Settings,” while preserving existing capabilities and behavior. Show the latest edition date in the reader's local timezone; show “No editions yet” when none exists and “Date unavailable” for an invalid date.

## Budget
- max_attempts: 3
- max_duration: 4h
- max_tool_calls: 50 per resumed session (owner renewed 2026-11-04)

## Exception policy
- on_verification_failure: retry_once_then_block
- on_seam_warning: recall_rules_then_continue
- on_budget_exhausted: block_with_incomplete_list

## Plan
### Responsibility split
Keep draft, save and preview state in `SettingsSurface.svelte`, the single owner shared by both callers. Extract the preview presentation into a small settings component; it receives the existing preview state and callbacks and does not compose or save. Keep navigation and dialog lifecycle in their existing containers.

### Confirmed homepage direction
1. Use the `A · Footer` option in `docs/mockups/homepage/study-paper-settings.html` as a placement reference. Integrate a visibly labeled settings control into the existing cover footer, not as an overlaid story or an extra-height strip. Keep the cover's read action separate and valid; do not nest an interactive control in a link.
2. Show the date of the most recent edition, even when it is today, instead of a date that merely means today. `frontend/src/routes/home/+page.svelte` already formats `data.latest.composed_at`; confirm timezone and the never-published / invalid-date presentation before implementation. Preserve issue information where space permits.
3. The real homepage currently loads the default paper and offers Covers and List, an empty/error state, read status, and the `?paper-settings` dialog entry. Preserve viable settings access and reading in every relevant state and view; do not infer multiple-paper support from the mockup.

### Confirmed settings direction
4. Implement the `B · Sections first` starting view from `docs/mockups/homepage/study-settings-workspace.html`: show the paper preview on the left and open directly to sections and sources on the right. Hide the full navbar and provide a clear return to the newsstand. The mockup is illustrative, not a working preview or an instruction to remove existing controls; preserve capabilities and adapt the layout for mobile.
5. Review the proposed ADR-0043 one-surface/page/dialog decision and existing links (`?paper-settings`, `?section`), source entry points, and draft ownership before changing navigation. Preserve compatibility or explicitly get approval for a change; follow any applicable ADR/seam gate.
6. Make the smallest cohesive implementation. `SettingsSurface.svelte` currently owns draft state, previews, schedule, source routing and layout editing; inspect its callers and propose a split by responsibility before extending it. Reuse the real preview and save contracts rather than building a second form or simulated renderer.
7. Add focused tests for cover entry, date/empty states, navigation and draft safety; exercise current settings capabilities and preview. Run the full frontend gate on the final revision and review screenshots.

### Details to resolve during implementation
- Preserve existing settings controls and the distinction between section source selection and source management; ask before removing or changing behavior.
- Preserve unsaved-change protection on return, and adjust ADR-0043 during implementation as needed.
- Confirm timezone and wording for the last-edition date, including no edition / unavailable date, where existing behavior does not settle them.
- Preserve the `?section` deep link into the workspace; the `?paper-settings` dialog entry is deleted with the owner's approval (2026-11-04).

## Progress
- 2026-11-04: Owner confirmed the homepage Settings entry should open a full-page workspace, matching the mockup, instead of a popup. Preserve existing popup deep links for compatibility. Owner also asked to prefer the selected mockup's styling throughout the desk rather than retaining the existing Svelte presentation; interpreted as the paper-settings desk unless clarified otherwise.
- 2026-11-04: Owner chose the compact footer option and confirmed the cover should show the most recent edition date, including today. The paper-left / settings-right reference is layout inspiration only. The owner agreed to hide the full navigation in settings and update the ADR during implementation.
- 2026-11-04: Owner selected `B · Sections first` in the settings workspace study and requested handoff to another implementation agent. This selects the starting layout, not every illustrative control value.
- 2026-11-04: Partial implementation: separate cover read and settings controls, latest edition date, list and empty-state settings entry, preview-first order, and dialog dirty-close confirmation. The sections-first controls, navbar removal, ADR update, presentation split, date edge cases and visual inspection remain.
- 2026-11-04: Owner confirmed mockup-aligned visuals and copy without removing existing capabilities, and local edition dates with explicit empty/invalid labels. Changed settings entry labels, local date formatting after hydration, and the no-edition label. Focused Playwright checks passed for cover and list access and a timezone date boundary. More date-state tests and the workspace remain.
- 2026-11-04: Owner approved deleting the legacy paper-settings card (the dialog container) and asked to keep the mockup B styling throughout the desk. Deleted `SettingsDialog.svelte`, the `variant`/`onclose` dialog branch in `SettingsSurface.svelte`, `?paper-settings` handling in the home page, and `mayClose`; renamed `settings.dialog.e2e.ts` to `settings.entry.e2e.ts` and rewrote it for the workspace. Restyled the workspace to mockup B (two-column `.workspace` proportions with a breathing gap, wash-filled area tabs, section titles and intros, double-rule save bar) and applied apple-design motion: pointer-down press feedback on tabs, a 150ms cross-fade on area switch, negative tracking on display type, all with reduced-motion fallbacks. ADR-0043 now records the workspace as the only container. All 47 settings and home browser tests pass.

## Recall
### 2026-11-04T17:59:38+00:00 frontend: RULE-010, RULE-009, INBOX, INBOX, INBOX
### 2026-11-04T18:27:11+00:00 schema: INBOX, INBOX, INBOX, INBOX, INBOX
### 2026-11-04T18:27:11+00:00 composition: RULE-006, INBOX, INBOX, INBOX, INBOX
### 2026-11-04T18:27:11+00:00 api: INBOX, INBOX, INBOX, INBOX, INBOX
<!-- `harness recall --domain D --for TASK-DK0001` appends one `### ` line per domain.
     The gate (check --fail-on-seam) requires a line per touched seam domain. -->

## Artifacts
- `docs/mockups/homepage/study-paper-settings.html` — exploratory homepage study; footer placement is approved.
- `docs/mockups/homepage/study-settings-workspace.html` — linked settings study comparing overview-first and sections-first. Controls and preview are illustrative and do not persist.
- `docs/adr/0043-the-paper-settings-surface.md` — proposed existing decision to review.

## Claims
<!-- Structured, verifiable assertions. Fill in at terminal status.
     Kinds: command_ran | file_exists | gate_passed | criterion_met -->
- `command_ran`: `cd frontend && npm run check` — passed, 0 errors and warnings.
- `command_ran`: `cd frontend && npx playwright test src/routes/papers/settings.entry.e2e.ts src/routes/home.e2e.ts --workers=3` — 47 passed (2026-11-04, after the dialog deletion).
- `command_ran`: `make verify-fast` — passed: ruff, Pyrefly, import-linter, backend + harness fast tests (1017 passed), svelte-check 0 errors, scrub.
- `command_ran`: `make verify-full` — passed: backend (1017), slow (436), Vitest (1117 across 113 files), browser e2e (425). Zero failures. Local target reports Docker boot and OpenAPI drift run in CI and does not prove them locally.

## Blockers
- None known. Remaining: the desktop/mobile and reduced-motion screenshot review is still to be captured on the final revision.

## Terminal Status
- **Current state:** IN_PROGRESS — dialog container deleted, workspace restyled to mockup B with apple-design motion; `make verify-fast` and `make verify-full` both pass on this revision.
- **Next action:** Capture the desktop/mobile and reduced-motion screenshots, fill the remaining Claims, and gate to READY_FOR_REVIEW when the owner confirms.
- **PR:**
- **Merge commit:**

## Verification

``` bash
make verify-fast
```

## Abandoned
Abandoned 2026-11-15: expired composition direction; any code it left goes at plan step 9 (owner approved archiving; manager call on the reviewed-but-unmerged files).
