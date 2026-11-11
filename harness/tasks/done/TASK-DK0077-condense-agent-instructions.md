---
id: TASK-DK0077
title: "Condense agent instructions"
owner: "Dhruv Khatod"
branch: ""
base: "b5e78ddbb27fe608e61460ccf825d41e5af76b25"        # HEAD sha at task creation; the gate diffs base..HEAD
status: DONE
subproject: ""        # foundation | ingestion | composition | layout | onboarding
depends_on: []        # e.g. ["TASK-041"]
created: "2026-10-30"
updated: "2026-10-31"
---

## Goal

Condense the root, frontend, and backend AGENTS.md files for agents who start work at the repository root. Keep unique, actionable project guidance and remove duplicated policy or generic agent advice.

## Non-goals

Do not change project behavior, harness policy, or other documentation. Do not remove repetition that provides a useful, specific instruction at the point of use.

## Definition
- **Beyond the ask:** Preserve rules that contain repository-specific decisions or examples; do not blindly deduplicate at the expense of discoverability.
- **Raw material:** `AGENTS.md`, `frontend/AGENTS.md`, `backend/AGENTS.md`; user confirms agents start from root.
- **Method and tools:** Compare the files by policy and purpose, then edit only these three files with targeted changes. Prefer one authoritative home per shared rule and short local pointers only when they add useful context.
- **Independent proof:** Read all three revised files together; confirm shared policy is stated once, subproject guidance is distinct/actionable, and all references still resolve. Run the repository docs gate if applicable.
- **Rewritten ask:** Condense the three agent instruction files for root-starting agents by removing unnecessary repetition and generic advice while retaining unique, actionable repo guidance.

## Budget
- max_attempts: 3
- max_duration: 4h
- max_tool_calls: 50

## Exception policy
- on_verification_failure: retry_once_then_block
- on_seam_warning: recall_rules_then_continue
- on_budget_exhausted: block_with_incomplete_list

## Plan
1. Identify duplicated policy versus unique domain guidance in all three files.
2. Condense the files around root-level ownership and subproject-specific instructions.
3. Review the combined instructions and run the docs verification gate.

## Progress
- 2026-10-30: Reviewed the three instruction files together. Removed repeated frontend/backend copies of root policy, trimmed general workflow prose, retained domain-specific UI and backend guidance, and kept the harness command path while pointing command details to `--help` and the README.
- 2026-10-30: Kept explicit owner-alignment questions and restored the ASD-STE100 writing guide after the owner clarified that plain language is an intentional communication requirement.

## Recall
### 2026-10-30T22:24:28+00:00 tooling: RULE-013, RULE-011, RULE-008, INBOX, INBOX
<!-- `harness recall --domain D --for TASK-DK0001` appends one `### ` line per domain.
     The gate (check --fail-on-seam) requires a line per touched seam domain. -->

## Artifacts
- `AGENTS.md`
- `frontend/AGENTS.md`
- `backend/AGENTS.md`

## Claims
<!-- Structured, verifiable assertions. Fill in at terminal status.
     Kinds: command_ran | file_exists | gate_passed | criterion_met -->
- kind: command_ran
  command: git diff --check -- AGENTS.md frontend/AGENTS.md backend/AGENTS.md
  result: pass
- kind: criterion_met
  criterion: Shared instructions have one root-level source; subproject files retain only actionable local guidance, with proactive clarification and ASD-STE100 communication guidance preserved.
  evidence: Read all three revised files together.

## Blockers
- none

## Terminal Status
- **Current state:** In progress; awaiting docs gate.
- **Next action:** Run `harness task update TASK-DK0077 --status READY_FOR_REVIEW --docs-only`.
- **PR:** https://github.com/dkhatod/thedailytea/pull/89
- **Merge commit:**

## Verification

``` bash
make verify-fast
```
- **PR:** https://github.com/dkhatod/thedailytea/pull/101
