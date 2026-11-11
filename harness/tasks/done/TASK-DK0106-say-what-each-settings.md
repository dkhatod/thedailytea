---
id: TASK-DK0106
title: "Say what each settings control does"
owner: "Dhruv Khatod"
branch: ""
base: "fe31da9325901f1dc518a18bfb40ba2fc5bdeacf"        # HEAD sha at task creation; the gate diffs base..HEAD
status: DONE
subproject: "frontend"
depends_on: []
created: "2026-11-01"
updated: "2026-11-11"
---

## Goal

Make every settings control say what it will print.

Done means: no control is named after a schema field. Each section prints one
plain sentence about what it will contain, and "Allow older stories" names the
rule it switches and how many items it would add.

## Non-goals

- No layout or schema change. No new control.
- No redesign of the page structure (TASK-DK0104).
- No marketing copy and no new vocabulary a reader has to learn.

## Definition
- **Beyond the ask:** the honest fix for "Allow older stories" is to say what
  it does (`docs/composer-design.md`: an item older than the look-back window
  that has never printed may fill this block) and to show the count, so the
  reader chooses from evidence. A control that cannot explain itself in one
  sentence is a candidate for `Advanced`, not for a longer hint.
- **Raw material:** `docs/composer-design.md` §140 (the `allow_archive` rule),
  `docs/looks-and-arrangement-design.md` §9 (windows),
  `frontend/src/routes/papers/[slug]/settings/+page.svelte`,
  `frontend/src/lib/paper/layout.ts`, the coverage helpers in
  `frontend/src/lib/paper/coverage.ts`, `frontend/AGENTS.md` (show, don't
  tell), ASD-STE100 as the writing guide.
- **Method and tools:** a render test per rewritten control. Where a count is
  promised, it comes from data the page already has, not a second query. Keep
  the four item kinds and the tag rule unchanged in behaviour.
- **Independent proof:** `make verify-full`. Render tests assert the new
  sentences and the count; a Playwright test reads the section summary without
  opening a control. No control's accessible name is a bare field name.
- **Rewritten ask:** "Rewrite the settings copy so each control states the
  outcome and its evidence, and prove it with render tests."

## Budget
- max_attempts: 3
- max_duration: 4h
- max_tool_calls: 50

## Exception policy
- on_verification_failure: retry_once_then_block
- on_seam_warning: recall_rules_then_continue
- on_budget_exhausted: block_with_incomplete_list

## Plan
1. `lib/paper/summary.ts`: the sentences, pure, unit-tested per rule
   (window, kinds, reach, page budget, block, archive bound).
2. The page prints one sentence per section and per block, and every label
   states the outcome instead of the field name.
3. `settings.copy.e2e.ts`: read the sentences without opening a control, and
   fail when any control's accessible name is a bare field name.

## Progress
- 2026-11-01: the archive count is the block's cap ("Up to 4 more items can
  come from it"), on the owner's decision. The settings page never reads items,
  so a true count would be a compose-shaped read per page load.
- 2026-11-01: renamed the controls to their outcomes — Length, How far back,
  What prints, Items — and the empty tag field and unticked kinds now say what
  they mean ("Leave it empty and every source prints", "Nothing ticked prints
  every kind"). Blocks are "Lead story", "Brief", "Story".
- 2026-11-01: the block look and width also carried their hint in a `title`
  attribute, which is invisible on touch and to a screen reader. The block's own
  sentence now says it ("4 items, as covers, full-page width").

## Recall
### 2026-11-01T23:12:42+00:00 composition: RULE-006, INBOX, INBOX, INBOX, INBOX
### 2026-11-01T23:12:43+00:00 frontend: RULE-010, RULE-009, INBOX, INBOX, INBOX
<!-- `harness recall --domain D --for TASK-DK0001` appends one `### ` line per domain.
     The gate (check --fail-on-seam) requires a line per touched seam domain. -->

## Artifacts
- design: ADR-0043 (`docs/adr/0043-the-paper-settings-surface.md`)

## Claims
<!-- Structured, verifiable assertions. Fill in at terminal status.
     Kinds: command_ran | file_exists | gate_passed | criterion_met -->
- kind: file_exists
  path: frontend/src/lib/paper/summary.ts
- kind: file_exists
  path: frontend/src/routes/papers/settings.copy.e2e.ts
- kind: command_ran
  command: make verify-full
  result: pass — 965 backend, 419 harness, 1043 vitest, 402 Playwright
- kind: criterion_met
  criterion: no control is named after a schema field; each section prints one
    plain sentence about what it will contain; the archive switch names the rule
    and the bound.
  evidence: `settings.copy.e2e.ts` (4 cases) and `lib/paper/summary.test.ts`
    (10 cases).
- **Not proved:** the true number of archived items a block would add; the
  sentence states the cap instead, by the owner's decision.

## Blockers
- The validator still says "Pages" in a refusal while the control says
  "Length". Cosmetic, and TASK-DK0104 rewrites that copy.

## Terminal Status
- **Current state:** done for every control the page offers.
- **Next action:** none. The validator's fault copy still says "Pages"
  (`FIELD_LABELS` in `lib/paper/layout.ts`) while the control says "Length";
  unify it in TASK-DK0104, which rewrites that surface.
- **PR:**
- **Merge commit:**

## Verification

``` bash
make verify-fast
```
- **PR:** https://github.com/dkhatod/thedailytea/pull/101
