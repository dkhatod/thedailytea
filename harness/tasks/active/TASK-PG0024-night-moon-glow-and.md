---
id: TASK-PG0024
title: "Night moon glow and weather scene review"
owner: "Prajakta Gadhamsetty"
branch: ""
base: "72a8e1e45897d890d68d770342962ac745f3cec7"        # HEAD sha at task creation; the gate diffs base..HEAD
status: IN_PROGRESS
subproject: "frontend"        # foundation | ingestion | composition | layout | onboarding
depends_on: []        # e.g. ["TASK-041"]
created: "2026-11-09"
updated: "2026-11-09"
---

## Goal

Place a night-only moon and glow below the nav without obscuring text. Verify rendered contrast and report any gaps.

## Non-goals

Other product components, masthead styling, and day appearance.

## Definition
<!-- Read .agents/skills/be-ambitious/SKILL.md before you fill this in: the seven
     fields below are its output plus the four rules in AGENTS.md "Before you
     start", not a form to guess at. Fill it before Plan and do not start work
     until every field is answered. A task without a Definition is a request, not
     a task. Routine work still gets one line per field, plus one sentence saying
     why it is routine. -->
- **Assumptions and readings:** Use the left gutter below the nav; hide the disc if no safe space exists, but retain the glow.
- **Questions asked:** Owner confirmed placement to the left below the navigation. The narrow-screen fallback was an implementation choice.
- **Beyond the ask:** Check scrolling and actual composited backgrounds, not just CSS color declarations.
- **Raw material:** Rendered shared routes, backdrop CSS, masthead geometry, and WCAG contrast formula.
- **Method and tools:** Svelte CSS and targeted browser tests at multiple widths.
- **Independent proof:** Browser geometry and rendered contrast measurements, plus targeted tests.
- **Rewritten ask:** Add a decorative night moon and glow without obscuring content; verify actual rendered text contrast against WCAG AA.

## Budget
- max_attempts: 3
- max_duration: 4h
- max_tool_calls: 50

## Exception policy
- on_verification_failure: retry_once_then_block
- on_seam_warning: recall_rules_then_continue
- on_budget_exhausted: block_with_incomplete_list

## Plan
1. Place the disc in a safe gutter and separate the glow from it.
2. Measure overlap and contrast on shared pages and narrow viewports.
3. Run focused tests and report the evidence and any limits.

## Progress
- 2026-11-09: Separated the glow and placed the disc below the nav. Replaced the runtime geometry check with a CSS gutter placement after review. Restored a subdued night snowbank and checked rendered representative sky pixels for snow and blizzard.

## Recall
### 2026-11-09T18:29:20+00:00 frontend: RULE-010, RULE-009, INBOX, INBOX, INBOX
<!-- `harness recall --domain D --for TASK-DK0001` appends one `### ` line per domain.
     The gate (check --fail-on-seam) requires a line per touched seam domain. -->

## Artifacts
- `frontend/src/lib/weather/WeatherBackdrop.svelte`
- `frontend/src/routes/home/moon-glow.e2e.ts`

## Claims
<!-- Structured, verifiable assertions. Fill in at terminal status.
     Kinds: command_ran | file_exists | gate_passed | criterion_met -->
- kind: command_ran
  command: npx playwright test --config moon-check.config.ts
  result: pass (19 tests; temporary config used port 4174 because port 4173 was occupied, then removed)
- kind: command_ran
  command: ./node_modules/.bin/svelte-check --tsconfig ./tsconfig.json
  result: pass
- kind: command_ran
  command: npm run test:unit -- --run src/lib/weather/weather.test.ts
  result: pass (13 tests)

## Blockers
- Full gate stopped in backend setup because the configured test database URL contains literal quotes.
- Page-wide rendered WCAG AA and collision safety in every dynamic state remain unverified; screenshot sampling of overlapping text rectangles is not reliable.

## Terminal Status
- **Current state:** Blocked; targeted checks pass, full gate and complete contrast proof remain outstanding.
- **Next action:** Correct the test database URL and audit composited text at all affected states.
- **PR:** none
- **Merge commit:** none

## Verification

``` bash
make verify-fast
```
