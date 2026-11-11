---
id: TASK-DK0136
title: "Explore three editorial workspace identities"
owner: "Dhruv Khatod"
branch: ""
base: "566c4dff8c68b4677625ee604516b15aaf35108b"        # HEAD sha at task creation; the gate diffs base..HEAD
status: DONE
subproject: "frontend"        # foundation | ingestion | composition | layout | onboarding
depends_on: []        # e.g. ["TASK-041"]
created: "2026-11-05"
updated: "2026-11-11"
---

## Goal

Showcase three distinct interactive editorial workspace identities that the owner can compare without replacing the current prototype.

## Non-goals

Do not modify production frontend, backend, preview semantics or the existing standalone prototype. The studies use simulated data.

## Definition
<!-- The agent fills this at creation, before Plan, and does not start work
     until all five are answered. A task without a Definition is a request,
     not a task. -->
- **Beyond the ask:** Make differences structural and typographic, preserve accessibility and clearly identify simulated proof behavior, and test the directions on mobile.
- **Raw material:** Owner's design feedback, the existing prototype, actual production preview and look picker, and approved composing-room, printer's-bench and marked-proof directions.
- **Method and tools:** Build a self-contained interactive study based on the existing mockup with distinct selectable visual directions; use Apple and editorial design skills, browser interactions and screenshots.
- **Independent proof:** Browser checks for each direction, screenshot inspection and owner comparison before production implementation.
- **Rewritten ask:** Showcase the three proposed workspace identities as comparable interactive mockups, while retaining keyboard/touch alternatives for block reordering.

## Budget
- max_attempts: 3
- max_duration: 4h
- max_tool_calls: 50

## Exception policy
- on_verification_failure: retry_once_then_block
- on_seam_warning: recall_rules_then_continue
- on_budget_exhausted: block_with_incomplete_list

## Plan
1. Record the approved directions and inspect prototype interactions.
2. Create three distinct selectable interactive studies with chevron disclosure and contextual reorder controls.
3. Check each direction on desktop and mobile, exercise interactions, and request owner review.

## Progress
- 2026-11-05: Owner requested all three proposed directions: composing room, printer's bench and marked-up proof. Existing prototype and production remain unchanged.

## Recall
### 2026-11-05T03:36:20+00:00 frontend: RULE-010, RULE-009, INBOX, INBOX, INBOX
<!-- `harness recall --domain D --for TASK-DK0001` appends one `### ` line per domain.
     The gate (check --fail-on-seam) requires a line per touched seam domain. -->

## Artifacts
- `docs/mockups/settings/workspace-studies.html`
- `docs/mockups/settings/workspace-studies.css`
- `/tmp/tdt-dk136-test.cjs` (local browser test)

## Claims
<!-- Structured, verifiable assertions. Fill in at terminal status.
     Kinds: command_ran | file_exists | gate_passed | criterion_met -->
- kind: file_exists
  path: docs/mockups/settings/workspace-studies.html
- kind: file_exists
  path: docs/mockups/settings/workspace-studies.css
- kind: command_ran
  command: node /tmp/tdt-dk136-test.cjs
  result: pass; three directions, tag selection, block disclosure and accessible reorder, settings and 320px layout
- kind: command_ran
  command: additional Playwright direct-link checks at 390px
  result: pass; all directions, tag inspection, drag, reduced motion and mobile overflow

## Blockers
- none

## Terminal Status
- **Current state:** Three interactive studies built and browser-checked; gate pending.
- **Next action:** Gate and ask the owner to compare the studies before production work.
- **PR:**
- **Merge commit:**

## Verification

``` bash
make verify-fast
```
- **PR:** https://github.com/dkhatod/thedailytea/pull/101
