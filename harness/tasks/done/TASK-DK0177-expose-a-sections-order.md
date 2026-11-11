---
id: TASK-DK0177
title: "Expose a section's order and quiet line"
owner: "Dhruv Khatod"
branch: ""
base: "8a55a6c6aa6e92fb09435f24237ac8a4c55410d4"        # HEAD sha at task creation; the gate diffs base..HEAD
status: DONE
subproject: ""        # foundation | ingestion | composition | layout | onboarding
depends_on: []        # e.g. ["TASK-041"]
created: "2026-11-07"
updated: "2026-11-11"
---

## Goal

Two settings the composer has always honoured become the reader's: a section's
**order** (which ranker picks its stories) and its **quiet line** (the sentence a
section prints when its sources have nothing new). Both were author-only — a
reader could see "Nothing new today." and could not change it, and could never
ask for "starting soonest" without editing layout JSON.

## Non-goals

- A new ranker. The surface offers the three the backend registry has
  (`newest_first`, `soonest_first`, `source_priority`).
- Section `cap`, `repeat`, `span` and `style`, which stay author-only: a `cap`
  reads as a second `max`, and the rest are the preset's shape.
- Any composer change. Both keys were already read (`selection.py` ranks by
  `rank`, `editions.py` prints `empty`).

## Definition
- **Beyond the ask:** the order menu says *why* each choice is worth making, in
  text rather than a tooltip (the surface rule from TASK-DK0105: a hint must be
  readable, not hover-only). And the rank vocabulary gets a parity test against
  `app/rankers`, so a ranker added on one side fails there instead of at save
  time with `bad_value`.
- **Raw material:** `_rank` in `services/layouts.py` (already validated against
  `RANKERS`), `services/editions.DEFAULT_QUIET`, the section editor's existing
  "Look back" segmented control, and `applyLayoutForm`'s merge rule (a field the
  form omits keeps the stored value).
- **Method and tools:** the merge first, with tests for the three cases the form
  can send — a value, an unknown value (stored one stands), an absent field.
  Then the controls, then the e2e that saves and re-reads the layout.
- **Independent proof:** `layout.test.ts` (merge), `rank.parity.test.ts`
  (vocabulary), `settings.layout.e2e.ts` (the reader's path: pick, save, reload,
  and the stored layout the composer will read).
- **Rewritten ask:** "Put a section's order and quiet line on the surface, with
  the rank vocabulary held to the backend registry and every hint in text."

## Budget
- max_attempts: 3
- max_duration: 2h
- max_tool_calls: 80

## Exception policy
- on_verification_failure: retry_once_then_block
- on_seam_warning: recall_rules_then_continue
- on_budget_exhausted: block_with_incomplete_list

## Plan
1. `RANK_CHOICES` and `DEFAULT_RANK` in `paper/layout.ts`, plus the merge.
2. The two controls in the section editor, with the hint as text.
3. `rank.parity.test.ts`, the merge tests, and the e2e.
4. `docs/composer-extensibility.md` §9: both rows move out of the author-only
   table and into the surface table.

## Progress
- 2026-11-08: found by the settings audit in TASK-DK0175 — the composer ranked
  sections three ways and the surface could reach none of them.
- 2026-11-08: the hint-as-tooltip version failed an existing e2e by design
  (`settings.layout.e2e.ts` asserts the folio carries no `[title]` attributes,
  so a hint is always readable text). The hint now prints under the menu and
  follows the choice.
- 2026-11-08: `npx vitest run` 1184 passed; `settings.layout.e2e.ts` 12 passed.

## Recall
### 2026-11-08T00:00:00+00:00 layout: TASK-DK0105, ADR-0038

## Artifacts
- `frontend/src/lib/paper/layout.ts` (`RANK_CHOICES`, the merge)
- `frontend/src/lib/settings/SettingsSurface.svelte` (Order, When quiet)
- `frontend/src/lib/paper/rank.parity.test.ts`, `frontend/src/lib/paper/layout.test.ts`,
  `frontend/src/routes/papers/settings.layout.e2e.ts`

## Claims
- kind: command_ran
  command: npx vitest run (frontend)
  result: pass (1184 tests, 121 files)
- kind: command_ran
  command: npx playwright test src/routes/papers/settings.layout.e2e.ts
  result: pass (12 tests)
- kind: command_ran
  command: npx svelte-check --threshold error
  result: pass (0 errors, 0 warnings)
- kind: criterion_met
  criterion: a reader can change a section's order and quiet line, and the paper
    keeps both
  evidence: settings.layout.e2e.ts picks "Starting soonest", fills the line,
    saves, reloads, and asserts the stored layout carries soonest_first and the
    sentence
- kind: criterion_met
  criterion: the order menu offers exactly the rankers the backend has
  evidence: rank.parity.test.ts reads app/rankers/__init__.py
- kind: criterion_met
  criterion: every hint is readable text, not a hover title
  evidence: the hint prints under the menu; the folio's no-[title] assertion in
    settings.layout.e2e.ts still passes

## Blockers
- none

## Terminal Status
- **Current state:** work complete, awaiting review
- **Next action:** review.
- **PR:**
- **Merge commit:**

## Verification

``` bash
npx vitest run          # in frontend/
npx playwright test src/routes/papers/settings.layout.e2e.ts
```
- **PR:** https://github.com/dkhatod/thedailytea/pull/101
