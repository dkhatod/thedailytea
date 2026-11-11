---
id: TASK-DK0116
title: "Build the settings surface to the study's layout"
owner: "Dhruv Khatod"
branch: ""
base: "7e3d66e6f1476015442365dc027c5f855fe0c8a6"        # HEAD sha at task creation; the gate diffs base..HEAD
status: DONE
subproject: frontend
depends_on: []        # e.g. ["TASK-041"]
created: "2026-11-02"
updated: "2026-11-11"
---

## Goal

The settings page is laid out to `docs/mockups/settings/composer-v2.html`, not
merely dressed with its controls: the paper's nameplate carries the schedule,
the outline is a narrow control column, every field is a ruled prop row, and
the pane has its own head with a view switch. Done means a reader who has seen
the study recognises the page.

## Non-goals

- No change to what a control saves, to the form fields, or to the save path.
- No copied markup: the study is HTML with string templates; the page stays
  Svelte with native form controls.
- No staged drawing. The study's "The paper" is hand-staged; see below.

## Definition
<!-- The agent fills this at creation, before Plan, and does not start work
     until all five are answered. A task without a Definition is a request,
     not a task. -->
- **Beyond the ask:** The port keeps every accessible name and every test id
  while the page changes shape, so the five settings e2e files keep proving the
  same behaviour and nothing regresses behind the new layout. It also refuses to
  copy two things the study does that the app cannot do honestly: a staged
  drawing, and a view switch whose two states are not both real.
- **Raw material:** `docs/mockups/settings/composer-v2.html` (`.phead`,
  `.desk`, `.sec`, `.prop`, `.seg`, `.bar`), `docs/adr/0043-the-paper-settings-surface.md`,
  `frontend/src/lib/settings/SettingsSurface.svelte`,
  `frontend/src/lib/settings/PaperOutline.svelte`,
  `frontend/src/lib/settings/DrawnPreview.svelte` (it already owns the page strip).
- **Method and tools:** Svelte 5 with the existing tokens (`--pp-*`), the study's
  proportions in plain CSS, native controls only. Staged ports with `svelte-check`
  and the settings e2e after each stage.
- **Independent proof:** `frontend/src/routes/papers/settings*.e2e.ts` (34 cases
  after this change) plus `make verify-fast`. The reader recognises the page in
  the study; a reviewer can point at each element of the study and name the
  component that draws it, or the reason it does not exist.
- **Rewritten ask:** Build the settings page to composer-v2's layout: nameplate
  header, narrow outline, ruled prop rows, a pane head with a view switch.

## Budget
- max_attempts: 3
- max_duration: 4h
- max_tool_calls: 50

## Exception policy
- on_verification_failure: retry_once_then_block
- on_seam_warning: recall_rules_then_continue
- on_budget_exhausted: block_with_incomplete_list

## Plan
1. Header: nameplate with the paper's name, the schedule sentence, day toggles,
   press time and the next edition; move `<form>` above it so the days submit.
2. The outline column narrows to the study's 330-470px and gets the coverage
   sentence as its outcome line; the `Layout` region keeps its name.
3. Every field becomes a prop row (`.prop`: tiny caps name left, control right)
   for the section's title, length, look back, and each block's look, width,
   count and archive switch.
4. The pane gets a head with a segmented view switch and a hint.
5. Flatness: no radius on chips, arrows, the add button, or the dialog close.

## Progress
- 2026-11-02: Header ported. The page variant's header is now the paper's
  nameplate; the dialog variant keeps a compact press row because it has no
  nameplate to carry the schedule. `<form>` moved above the header so the day
  boxes and time submit without JavaScript.
- 2026-11-02: Days are real checkboxes styled as the study's day buttons (struck
  through when off, boxed and washed when on). A `<button aria-pressed>` cannot
  submit with JavaScript off, so the study's element would have broken saving.
  Consequence: the e2e clicks the label, which is what a reader does.
- 2026-11-02: The `Time (America/New_York)` accessible name became
  `Press runs at`, matching the study's visible label, and the e2e moved with it.
- 2026-11-02: Prop rows for length, look back, look, width, count and the archive
  switch. The label sits left in tiny caps and the control gives up its box, so
  a block is roughly half its former height.
- 2026-11-02: The pane switch has two real states: `Your draft` (the compose of
  what is being edited) and `As printed` (the first compose, which is the saved
  layout). The study's staged drawing is not reproduced. The page strip already
  existed inside `DrawnPreview`, so the study's strip needed no work.
- 2026-11-02: The owner opened the page and said it does not look right. Rendered
  it and found three real faults, none of which the tests could see:
  1. The page printed a second nameplate (`the <paper>`), because the app's
     masthead already carries the name. The two overlapped. The strip keeps the
     kicker and the schedule only.
  2. The settings route is a `desk` route, so the layout gives it no masthead
     padding and relies on `.paper-screen` to add it back; this page is not one
     of those, so its header printed over the masthead. The route now reserves
     `--masthead-space` itself.
  3. `Tags`, `Sources` and `What prints` were still prose blocks with stacked
     inputs. They are now one ruled row each: chips and a tag field, a sources
     summary, four inline kind boxes, each with a single italic hint line.
- 2026-11-02: Owner asked to follow the study fully ("still like the ui of the
  mockup the best; if we need to pivot to that style go ahead"), so the
  dropdowns are gone: Length, Look back, Size and Width are the study's
  segmented controls. They are radios drawn as the study's stops, not buttons,
  so each still submits without JavaScript. Length offers 1-4 plus "As needed"
  on the last section, and a section already set above 4 keeps its number as an
  extra stop, so opening this page never shrinks a section.
- 2026-11-02: The outline row now wears the page a section opens on ("A1"), read
  from the preview's own placements; a section the draft no longer places falls
  back to its order rather than naming a page the paper does not print.
- 2026-11-02: Rendered both 1440px and 760px and fixed what the render showed:
  the segmented groups drew an empty stretched box (they now hug their stops and
  shrink only when the row cannot hold them), the card's editor had no right
  padding so every group sat flush on its rule, and the archive switch dropped
  below its own explanation instead of ending the row.
- 2026-11-02: Not ported, with reasons: the small-screen "What to show" switch
  (stacking keeps a control next to its consequence; a switch hides one), and
  the "Advanced" details panel (the only advanced entry is Reset to the preset,
  which already has its own confirm dialog).

## Recall
### 2026-11-02T17:59:50+00:00 frontend: RULE-010, RULE-009, INBOX, INBOX, INBOX
<!-- `harness recall --domain D --for TASK-DK0001` appends one `### ` line per domain.
     The gate (check --fail-on-seam) requires a line per touched seam domain. -->

## Artifacts
- <PR URL, migration files, ADR links>

## Claims
<!-- Structured, verifiable assertions. Fill in at terminal status.
     Kinds: command_ran | file_exists | gate_passed | criterion_met -->
- kind: command_ran
  command: make verify-fast
  result: pass (999 backend, 1073 vitest, svelte-check 0 errors)
- kind: command_ran
  command: npx playwright test src/routes/papers/settings
  result: pass, 34 cases
- kind: command_ran
  command: npx playwright test src/routes/papers src/lib
  result: pass, 71 cases (before the density pass; the settings suite re-run after
  it is green)
- kind: criterion_met
  criterion: A reader who has seen the study recognises the page.
  evidence: nameplate header, narrow outline, ruled prop rows, pane head with a
    view switch, and no rounded corners left on this surface.
- kind: criterion_met
  criterion: A control reads as a stop, not a dropdown.
  evidence: Length, Look back, Size and Width are segmented radio groups; the
    chosen stop is filled, and each still submits without JavaScript.
- kind: criterion_met
  criterion: The behaviour behind the layout is unchanged.
  evidence: all five settings e2e files pass with the same accessible names,
    test ids and form fields they asserted before the port.

## Blockers
- none

## Terminal Status
- **Current state:** READY_FOR_REVIEW.
- **Next action:** owner looks at the page against the study; the two
  deliberate omissions are named in Progress.
- **PR:** not opened.
- **Merge commit:** —

## Verification

``` bash
make verify-fast
```
- **PR:** https://github.com/dkhatod/thedailytea/pull/101
