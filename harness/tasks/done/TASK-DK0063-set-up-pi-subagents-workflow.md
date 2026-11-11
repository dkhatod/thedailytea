---
id: TASK-DK0063
title: "Set up pi-subagents workflow"
owner: "Dhruv Khatod"
branch: ""
base: "596aa98c1488816347c0ba48587cb4d4bf5de13c"        # HEAD sha at task creation; the gate diffs base..HEAD
status: DONE
subproject: ""        # foundation | ingestion | composition | layout | onboarding
depends_on: []        # e.g. ["TASK-041"]
created: "2026-10-29"
updated: "2026-10-31"
---

## Goal

Install the verified `pi-subagents` package project-locally and configure Luna as an optional read-only scout and Terra as an async writer that can request Sol's decisions. Keep delegation selective, avoid automatic review, bound concurrency and cost, and document how sessions and project memory are reused. Verify installed-version support for the handoff loop before removing brl-subagent.

## Non-goals

Do not alter application code, unrelated working-tree changes, user-level Pi settings, or global model defaults. Do not create a reviewer pipeline, an all-tasks multi-agent flow, or custom extension code where package configuration and instructions suffice.

## Definition
<!-- The agent fills this at creation, before Plan, and does not start work
     until all five are answered. A task without a Definition is a request,
     not a task. -->
- **Beyond the ask:** Preserve any existing in-progress work, validate installed package behavior and config schema, and keep a reversible migration path until the supervisor round-trip is proven.
- **Raw material:** User's handoff and acceptance criteria; `AGENTS.md`; `.pi/agents/luna-scout.md`, `.pi/agents/terra-worker.md`; local Pi 1.3.0 and model catalog; upstream `pi-subagents` agents, workflows, tool-reference, configuration, and models docs; existing `.pi/brl-subagent` templates.
- **Method and tools:** Inspect repo and environment; use the project-local `npm:pi-subagents`; configure minimal agent profiles and conservative documented budgets; update only relevant orchestration instructions; run extension doctor/config validation and a real async child-to-supervisor exchange if credentials permit.
- **Independent proof:** Installed package's own doctor/config validation and a recorded async child requesting a decision, receiving a supervisor reply, and completing; read-only scout restrictions and limits checked against installed schema.
- **Rewritten ask:** Replace brl-subagent with a project-local pi-subagents setup matching the handoff, preserve unrelated checkout work, verify actual decision handoff and agent permissions, and defer removing brl resources until the new path is proven.

## Budget
- max_attempts: 3
- max_duration: 4h
- max_tool_calls: 50

## Exception policy
- on_verification_failure: retry_once_then_block
- on_seam_warning: recall_rules_then_continue
- on_budget_exhausted: block_with_incomplete_list

## Plan
1. Confirm package/version compatibility, project-local trust/config behavior, and model IDs; preserve existing checkout state.
2. Install locally; adapt existing Luna/Terra profiles; configure limits; update `AGENTS.md` workflow rules.
3. Validate configuration and agent discovery, prove or explicitly block on the async supervisor loop, then remove brl setup only after proof.

## Progress
- 2026-10-29: Confirmed Pi 1.3.0 on macOS ARM64 and resolved model IDs (`openai/gpt-6-luna`, `openai/gpt-6.1-terra`, `openai/gpt-6.1-sol`). Installed npm `pi-subagents` 0.84.0 project-locally. Adapted the existing agent files and orchestration guidance; disabled unused built-in agents. Fixed frontmatter parsing after live discovery revealed leading blank lines caused silent skips.
- 2026-10-29: Verified doctor/discovery and completed an async Terra → `contact_supervisor(need_decision)` → Sol reply → Terra continuation test. Removed `.pi/brl-subagent` after the new path passed. `make verify-fast` exited 0.

## Recall
### 2026-10-29T18:53:23+00:00 tooling: RULE-013, RULE-011, RULE-008, INBOX, INBOX
<!-- `harness recall --domain D --for TASK-DK0001` appends one `### ` line per domain.
     The gate (check --fail-on-seam) requires a line per touched seam domain. -->

## Artifacts
- `.pi/settings.json` and `.pi/npm/package*.json`: project-local package install and builtins setting.
- `.pi/agents/terra-worker.md`, `.pi/agents/luna-scout.md`: project role definitions.
- `AGENTS.md`: `pi-subagents` orchestration policy.

## Claims
- kind: command_ran
  command: `pi install npm:pi-subagents --local`
  result: installed `pi-subagents` 0.84.0 project-locally; audit reported 0 vulnerabilities.
- kind: command_ran
  command: `pi -a --print --model openai/gpt-6.1-sol` (doctor/list)
  result: passed; extension operational; only luna-scout and terra-worker active; both model/tool mappings confirmed.
- kind: criterion_met
  criterion: Terra can ask Sol a design question, receive an answer, and resume.
  evidence: one async Terra child sent `contact_supervisor` with `need_decision`, received Sol's A reply, continued, and completed with `ok: true`.
- kind: criterion_met
  criterion: Luna is read-only and spawned only when useful; review is opt-in.
  evidence: doctor/list confirmed Luna's read/grep/find/ls-only tool set and read-only role; project policy makes scouting optional and review explicit-request-only.
- kind: command_ran
  command: `make verify-fast`
  result: exit 0; backend/harness tests 681 passed, 6 skipped; svelte-check 0 errors and 0 warnings.
- kind: criterion_met
  criterion: related work can reuse context, unrelated tasks start fresh, and Terra reports changed files and actual verification.
  evidence: Terra uses project-scoped role memory; instructions specify resuming related children and fresh context for unrelated work; Terra prompt requires concise actual-results handoff.

## Blockers
- `pi-subagents` doctor reported its optional `chain-runs` directory missing. No chains are configured or used; single-agent async child and supervisor flow passed.
- Cost/token budgets are call-level safeguards. Per installed schema, hard usage caps prevent subsequent launches after usage reconciliation but do not stop active children; the policy therefore avoids hard budgets on Terra.

## Terminal Status
- **Current state:** `READY_FOR_REVIEW`; `harness task update TASK-DK0063 --status READY_FOR_REVIEW --full` passed.
- **Next action:** Human review; no PR requested.
- **PR:** https://github.com/dkhatod/thedailytea/pull/89
- **Merge commit:** none

## Verification

``` bash
make verify-fast
```
- **PR:** https://github.com/dkhatod/thedailytea/pull/101
