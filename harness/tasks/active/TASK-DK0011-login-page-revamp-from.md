---
id: TASK-DK0011
title: "Login page revamp from login-final.html mockup"
owner: "Dhruv Khatod"
branch: ""
base: "3c7c981ccd091bbaa24e8a64fb83f49f717a3611"        # HEAD sha at task creation; the gate diffs base..HEAD
status: IN_PROGRESS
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
- No route merge: `/login` and `/register` stay separate routes.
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
  ask-first-with-tradeoffs rule. Branch: feat/login-page-revamp.

## Recall
<!-- `harness recall --domain D --for TASK-DK0001` appends one `### ` line per domain.
     The gate (check --fail-on-seam) requires a line per touched seam domain. -->

## Artifacts
- <PR URL, migration files, ADR links>

## Claims
<!-- Structured, verifiable assertions. Fill in at terminal status.
     Kinds: command_ran | file_exists | gate_passed | criterion_met -->
- kind: command_ran
  command: make verify-fast
  result: pass
- kind: file_exists
  path: backend/app/plugins/rss.py
- kind: criterion_met
  criterion: <text from Goal>
  evidence: <link or command output>

## Blockers
- none

## Terminal Status
- **Current state:**
- **Next action:**
- **PR:**
- **Merge commit:**

## Verification

``` bash
make verify-fast
```
