---
id: TASK-PG0037
title: "Fix night page heading contrast"
owner: "Prajakta Gadhamsetty"
branch: ""
base: "c2e5b469ec267b17a761fba06e5fb83d754572a1"        # HEAD sha at task creation; the gate diffs base..HEAD
status: BLOCKED
subproject: ""        # foundation | ingestion | composition | layout | onboarding
depends_on: []        # e.g. ["TASK-041"]
created: "2026-11-11"
updated: "2026-11-11"
---

## Goal

Match night-mode headings and subheadings on Sources, Archive, and Profile to the Home palette.

## Non-goals

Do not change day mode or dark text on light newspaper and source cards.

## Definition
<!-- Read .agents/skills/be-ambitious/SKILL.md before you fill this in: the seven
     fields below are its output plus the four rules in AGENTS.md "Before you
     start", not a form to guess at. Fill it before Plan and do not start work
     until every field is answered. A task without a Definition is a request, not
     a task. Routine work still gets one line per field, plus one sentence saying
     why it is routine. -->
- **Assumptions and readings:** The owner wants the page-level heading palette used on Home, not a redesign of card content.
- **Questions asked:** none needed — the reported mismatch has one direct fix.
- **Beyond the ask:** Preserve contrast on both dark page surfaces and light cards.
- **Raw material:** Browser-computed colors on the four real pages and the existing scoped night styles.
- **Method and tools:** Apply shared night heading tokens only to affected page headings and verify them in a browser at multiple widths and in day mode.
- **Independent proof:** Computed colors match Home on the affected dark surfaces and light-card text stays dark.
- **Rewritten ask:** Match Home's readable night heading palette across Sources, Archive and Profile without changing day mode or paper-card contrast.

## Budget
- max_attempts: 3
- max_duration: 4h
- max_tool_calls: 50

## Exception policy
- on_verification_failure: retry_once_then_block
- on_seam_warning: recall_rules_then_continue
- on_budget_exhausted: block_with_incomplete_list

## Plan
1. Measure current heading colors on the four pages.
2. Share the Home palette with the requested dark-surface headings; classes at risk: duplication and contrast on light cards.
3. Verify the actual rendered pages in night and day modes and commit the change.

## Progress
- Measured the four pages and applied shared night heading tokens only to dark page surfaces.

## Recall
### 2026-11-11T17:34:49+00:00 frontend: RULE-010, RULE-009, INBOX, INBOX, INBOX
<!-- `harness recall --domain D --for TASK-DK0001` appends one `### ` line per domain.
     The gate (check --fail-on-seam) requires a line per touched seam domain. -->

## Artifacts
- `frontend/src/routes/night.css`

## Claims
<!-- One row per claim. Every row needs a probe and a result. `not proved` is mandatory, even
     if it says "nothing beyond this row" - a claim without its negative is the defect this
     column exists to stop. `make audit-tasks` checks this file and every other.
     Legacy files still use the structured `- kind:` list below; both shapes are accepted. -->

| claim | probe | result | not proved |
|---|---|---|---|
| Sources, Archive and Profile headings match Home at night | Browser computed styles on all four pages | All page headings were rgb(244, 232, 207); supporting labels were rgb(205, 187, 160) | Does not measure every text element on the pages. |
| Day mode and light newspaper ink remain unchanged | Browser computed styles in both modes | Day Sources and Archive retained their original dark colors; Archive cover remained dark in night mode | Does not cover every source card state. |
| The affected pages remain readable on mobile | Browser inspection at 390 pixels | Sources, Archive and Profile headings and supporting labels were visible without horizontal page overflow | Does not cover every viewport or weather state. |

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
- Full review gate not rerun; the prior gate reported separate browser-suite failures.

## Terminal Status
- **Current state:** Requested heading contrast fixed and visually verified.
- **Next action:** Resolve the existing browser-suite blockers before the full review gate.
- **PR:** none
- **Merge commit:** none

## Verification

Browser checks covered all three pages and Home in day and night modes, plus mobile screenshots. No full gate was run.
