---
id: TASK-PG0036
title: "Apply night mode homepage mockup"
owner: "Prajakta Gadhamsetty"
branch: ""
base: "4d719119e6efd003d938b09c9d54943b4ace4004"        # HEAD sha at task creation; the gate diffs base..HEAD
status: BLOCKED
subproject: ""        # foundation | ingestion | composition | layout | onboarding
depends_on: []        # e.g. ["TASK-041"]
created: "2026-11-11"
updated: "2026-11-11"
---

## Goal

Apply the supplied night homepage mockup to the shared night backdrop, newsstand, and delivery scene.

## Non-goals

Do not change account appearance settings, weather selection, or day mode behavior.

## Definition
<!-- Read .agents/skills/be-ambitious/SKILL.md before you fill this in: the seven
     fields below are its output plus the four rules in AGENTS.md "Before you
     start", not a form to guess at. Fill it before Plan and do not start work
     until every field is answered. A task without a Definition is a request, not
     a task. Routine work still gets one line per field, plus one sentence saying
     why it is routine. -->
- **Assumptions and readings:** The mockup's visual treatment applies to shared weather-enabled pages and the delivery scene.
- **Questions asked:** The owner confirmed the shared night experience rather than newsstand only.
- **Beyond the ask:** Preserve readability, weather conditions, reduced motion, and accessible controls at mobile and desktop widths.
- **Raw material:** The supplied night-mode.html, actual rendered app, and existing weather and delivery components.
- **Method and tools:** Reuse the mockup's palette, motifs and layouts; inspect the real browser at multiple sizes and weather states.
- **Independent proof:** Browser inspection and focused weather, delivery, and appearance checks show the design and interactions work.
- **Rewritten ask:** Apply the supplied mockup across the shared night experience without breaking controls, weather, or reduced motion, and verify the rendered UI.

## Budget
- max_attempts: 3
- max_duration: 4h
- max_tool_calls: 50

## Exception policy
- on_verification_failure: retry_once_then_block
- on_seam_warning: recall_rules_then_continue
- on_budget_exhausted: block_with_incomplete_list

## Plan
1. Extract the mockup's visual language and align it with the existing shared backdrop and delivery scene.
2. Apply the shared sky, moon, weather treatment, cream paper, masthead and night delivery. Classes at risk: silent omission and stale appearance.
   Extract the shared night sky and delivery sky into focused components, and keep weather-night overrides in their own stylesheet, to respect recorded size budgets.
3. Inspect actual mobile and desktop pages, verify interactions, and record results.

## Progress
- Applied the mockup's warm sky, crescent, stars, lamp, cream covers and night delivery; checked desktop, mobile, profile and snowy weather in the browser.

## Recall
### 2026-11-11T17:20:56+00:00 frontend: RULE-010, RULE-009, INBOX, INBOX, INBOX
<!-- `harness recall --domain D --for TASK-DK0001` appends one `### ` line per domain.
     The gate (check --fail-on-seam) requires a line per touched seam domain. -->

## Artifacts
- `docs/mockups/homepage/night-mode.html` (owner-supplied, untracked)

## Claims
<!-- One row per claim. Every row needs a probe and a result. `not proved` is mandatory, even
     if it says "nothing beyond this row" - a claim without its negative is the defect this
     column exists to stop. `make audit-tasks` checks this file and every other.
     Legacy files still use the structured `- kind:` list below; both shapes are accepted. -->

| claim | probe | result | not proved |
|---|---|---|---|
| The shared night design follows the supplied mockup | Browser comparison of mockup and real home at 1280 and 390 pixels, plus mobile profile | Warm sky, lamp, crescent, stars and cream cover visible; no horizontal overflow | Does not cover every route or weather condition. |
| Snow remains legible at night | Browser scenario with a mocked snowy forecast | Snow visible; moon dimmed; foreground darkened after visual review | Does not measure contrast for every element. |
| Delivery behavior survives the night treatment | `npx playwright test src/routes/home/delivery.e2e.ts --workers=2` | 16 passed | Does not cover all possible browser engines. |
| Weather controls and reduced motion remain usable | `node src/lib/weather/browser-check.mjs` | Chromium and WebKit checks passed | Does not contact real weather providers. |
| Frontend and size checks pass | `npm run check` and `uv run python ../scripts/check_sizes.py` from frontend | 0 type errors and 0 size problems | Does not replace the full verification gate. |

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
- The full gate was not rerun. The prior full gate failed on untracked night-scene experiments and the unrelated no-JavaScript source-settings test.

## Terminal Status
- **Current state:** Mockup treatment and focused checks complete; full review gate remains unverified.
- **Next action:** Reconcile the outstanding full-gate browser failures before review.
- **PR:** none
- **Merge commit:** none

## Verification

Focused frontend, size, delivery, weather, and browser visual checks passed. The full gate was not rerun.
