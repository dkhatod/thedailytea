---
id: TASK-DK0060
title: "Restore auth scene layout after component extraction"
owner: "Dhruv Khatod"
branch: "fix/auth-scene-layout"
base: "f9f6973459e1f202c9e2733050f90f1cd4a65040"
status: DONE
subproject: "layout"
depends_on: []
created: "2026-10-22"
updated: "2026-10-22"
---

## Goal
Restore the centered login/register card and viewport light overlays that PR #56 accidentally removed.

## Non-goals
No redesign, auth behavior changes, light tuning, or reversal of the component extraction.

## Definition
- **Beyond the ask:** Prove actual browser geometry, not only SSR markup, for both routes on desktop and mobile; retain usable forms without JavaScript.
- **Raw material:** Commit 93da716 and its parent AuthScene.svelte; current localhost:5173/login computed styles; docs/mockups/login/login-final.html; existing tabs.e2e.ts.
- **Method and tools:** Git diff, Chrome computed styles, Playwright red/green geometry tests, restore only deleted owner CSS, Svelte autofixer and repo verification gates.
- **Independent proof:** Browser assertions fail before the CSS restoration and pass afterward; full repository verification attempted and exact limitations recorded.
- **Rewritten ask:** Restore pre-refactor login/register scene layout with the smallest root-cause fix and browser regressions for card geometry and non-interactive light overlays.

## Budget
- max_attempts: 3
- max_duration: 4h
- max_tool_calls: 70

## Exception policy
- on_verification_failure: retry_once_then_block
- on_seam_warning: recall_rules_then_continue
- on_budget_exhausted: block_with_incomplete_list

## Plan
1. Reproduce and compare styles with the pre-refactor component.
2. Add failing browser geometry tests for both routes and sizes.
3. Restore deleted scene/canvas styles; run focused tests, static checks, and full gate.

## Progress
- 2026-10-22: Reproduced in Chromium at 1200x818. Canvases have static positioning and 300x150 boxes; scene is block at y=300; card starts at x=-8. PR #56 commit 93da716 deleted .shade/.glow/.scene CSS instead of retaining it with their owner markup.

## Recall
### 2026-10-22T21:03:49+00:00 frontend: RULE-009, INBOX, INBOX, INBOX, INBOX

## Artifacts
- frontend/src/lib/auth/AuthScene.svelte
- frontend/src/routes/login/tabs.e2e.ts

## Claims
- kind: criterion_met
  criterion: Login/register cards are centered and light canvases stay out of document flow on desktop and phone.
  evidence: Four new Playwright regressions failed before restoration and passed afterward; production Chromium full suite 141 passed, focused WebKit 6 passed, Chromium without JavaScript 4 passed.
- kind: command_ran
  command: make verify-full
  result: Static checks and fast tests passed; full backend/harness 932 passed (6 skipped); frontend unit tests 462 passed. Browser launcher stopped at occupied port 4173. Built current tree and ran the full browser suite independently on 4174; 141 passed. Docker boot remains CI-only.
- kind: command_ran
  command: npx @sveltejs/mcp svelte-autofixer ./src/lib/auth/AuthScene.svelte
  result: No issues; existing effect/lifecycle suggestions unchanged. Active LSP has zero diagnostics with one push-only check inconclusive; svelte-check reports zero errors/warnings.

## Blockers
- Literal make verify-full cannot finish while existing user-owned preview occupies port 4173; equivalent browser coverage passed separately on port 4174.
- Manual Firefox check outstanding (known local Playwright Firefox launch limitation).

## Terminal Status
- **Current state:** DONE; user approved the visual fix, automatic fast gate passed, and task archived with PR #61.
- **Next action:** PR review and CI; manual Firefox check remains outstanding.
- **PR:** https://github.com/dkhatod/thedailytea/pull/61
- **Merge commit:**

## Verification
- `make verify-full`: constituent results and port limitation above. Log: harness-local/scratch/auth-verify-full.log.
- `cd frontend && npx playwright test --config ../harness-local/scratch/auth-production.config.mjs --workers 4`: 141 passed; production build included.
- `cd frontend && npx playwright test --config ../harness-local/scratch/auth-cross-browser.config.mjs src/routes/login/tabs.e2e.ts --workers 2`: 10 passed (6 WebKit, 4 no-JS Chromium).
- A dev-server run passed all four new tests but the existing tab DOM-preservation assertion failed once; unchanged assertion passed production Chromium and WebKit. No established cause; capture 66fd25f4-a0fe-4a01-b06b-3f2a9e558f05.
- Screenshot inspected: harness-local/scratch/auth-restored.png.
- PR preparation: automatic fast gate re-run passed; all 6 production Chromium login tests re-run passed. User confirmed the visual fix.
- Root-cause lesson captured: 6e5204e1-f6b9-40c2-8e1f-c1dd3a070628. Alternate-port lesson: e4883e7c-0a81-42ca-9de2-61ffe01adb7a.
- **PR:** https://github.com/dkhatod/thedailytea/pull/101
