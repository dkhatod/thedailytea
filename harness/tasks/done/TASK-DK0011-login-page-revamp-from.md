---
id: TASK-DK0011
title: "Login page revamp from login-final.html mockup"
owner: "Dhruv Khatod"
branch: ""
base: "3c7c981ccd091bbaa24e8a64fb83f49f717a3611"        # HEAD sha at task creation; the gate diffs base..HEAD
status: READY_FOR_REVIEW
subproject: "onboarding"        # foundation | ingestion | composition | layout | onboarding
depends_on: []        # e.g. ["TASK-041"]
created: "2026-10-17"
updated: "2026-10-17"
---

## Goal

Replace the `/login` and `/register` pages with the design from
`docs/mockups/login-final.html`: one shared `AuthScene` component (blurred
newspaper backdrop, WebGL day/night light engine, coffee ring, 5-sheet paper
stack, side tabs, peek-password, marginalia error notes, reduced-motion
support), full fidelity, fonts self-hosted via @fontsource. Login keeps
username+password; register keeps username, password, email, timezone.

## Non-goals

- No backend changes. No changes to `/v1/login` or `/v1/signup` semantics.
- No route merge: `/login` and `/register` stay separate routes; the tabs
  stay on one page client-side and keep the other route as the no-JS fallback.
- No changes to other pages or the edition reader.

## Budget
- max_attempts: 3
- max_duration: 4h
- max_tool_calls: 50

## Exception policy
- on_verification_failure: retry_once_then_block
- on_seam_warning: recall_rules_then_continue
- on_budget_exhausted: block_with_incomplete_list

## Plan
1. TDD: unit tests for light-engine interpolation (`light.ts`), failing first.
2. TDD: SSR render tests for `AuthScene` (both modes + server error notes).
3. Implement `light.ts` (shaders, keyframes, engine, cleanup).
4. Implement `AuthScene.svelte` (scene, card, forms, tabs, peek, notes).
5. Rewire `/login` and `/register` `+page.svelte`; delete `AuthCard.svelte` if unused.
6. Fonts via @fontsource; `make verify-fast`.

## Progress
- 2026-10-17: Task created. Scope confirmed with user: two routes + shared
  component, full fidelity, @fontsource fonts. AGENTS.md updated with the
  ask-first-with-tradeoffs rule. Branch: feat/login-page-final-mockup.
- 2026-10-17: Implemented via TDD (light.ts unit tests, AuthScene SSR render
  tests, red → green). d4fb4ff: scene + light engine + fonts; AuthCard deleted.
- 2026-10-17: e86dc50 — UTC appeared twice in the timezone select on newer ICU
  browsers (hard-coded fallback + supportedValuesOf) → keyed each crash;
  deduped, regression test mocks ICU to include UTC.
- 2026-10-17: 95580d3 — per user feedback: tabs now swap the form in place on
  one page (no navigation/remount; URL synced via history.replaceState; plain
  links for no-JS; form action follows visible mode). Card grown to 500×580
  with roomier gaps so the sign-up form is no longer cramped. New
  tabs.e2e.ts proves the in-place swap (marked DOM node survives).

## Recall
<!-- `harness recall --domain D --for TASK-DK0001` appends one `### ` line per domain.
     The gate (check --fail-on-seam) requires a line per touched seam domain. -->

## Artifacts
- Branch `feat/login-page-final-mockup`, commits d4fb4ff, e86dc50, 95580d3.
- `frontend/src/lib/auth/AuthScene.svelte` — shared scene (login/register
  modes), in-place tab swap, 500×580 card.
- `frontend/src/lib/auth/light.ts` + `shaders.ts` — day/night light engine.
- `frontend/src/routes/login/tabs.e2e.ts` — in-place toggle proof.
- 22 unit/render tests + 2 e2e tests; `@fontsource` fonts self-hosted.
- Deleted `frontend/src/lib/AuthCard.svelte`.

## Claims
- kind: command_ran
  command: make verify-full
  result: pass (backend 555, frontend 163+1 unit, 35 e2e at gate time)
- kind: command_ran
  command: npx playwright test (after 95580d3)
  result: pass (37, incl. 2 new tabs.e2e tests)
- kind: file_exists
  path: frontend/src/lib/auth/AuthScene.svelte
- kind: criterion_met
  criterion: Both pages match docs/mockups/login-final.html; tabs stay on one page
  evidence: Playwright screenshots day + night; tabs.e2e.ts (marked node survives swap)

## Blockers
- none

## Terminal Status
- **Current state:** READY_FOR_REVIEW — implementation complete on
  feat/login-page-final-mockup; verify-full passed at gate time, re-verified
  (unit 164, e2e 37, svelte-check clean) after the in-place-tabs iteration.
- **Next action:** human review + PR; move this file to harness/tasks/done/ on merge.
- **PR:** (not opened)
- **Merge commit:**

## Verification

``` bash
make verify-fast
```
- **PR:** https://github.com/dkhatod/thedailytea/pull/101
