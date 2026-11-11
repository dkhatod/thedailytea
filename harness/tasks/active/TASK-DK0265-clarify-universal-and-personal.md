---
id: TASK-DK0265
title: "Clarify universal and personal agent instructions"
owner: "Dhruv Khatod"
branch: ""
base: "98c1de6a0ced699790646eb75d3b1b7047700f19"        # HEAD sha at task creation; the gate diffs base..HEAD
status: IN_PROGRESS
subproject: "foundation"        # foundation | ingestion | composition | layout | onboarding
depends_on: []        # e.g. ["TASK-041"]
created: "2026-11-11"
updated: "2026-11-11"
---
## Goal

The root guidance says what every contributor must do and who owns it: universal obligations (tasks, invariants,
gates) stay in `AGENTS.md`; coordination with the owner (delegation, handoffs, question channels) moves to
`harness-local/AGENTS.md`. The evidence-discipline skill's trigger is broad enough that an agent invokes it for behaviour
work, not only for code that renders. Done means the root guidance is shorter without losing an obligation, every
instruction has one home, and `make verify-docs` passes on the final revision.

## Non-goals

No change to a gate's content or to an invariant. No rewrite of the skill's rules — only its trigger, if it was
under-read. No new document.

## Definition

**Confirmed by the owner (2026-11-11).** The manager reconstructed this task's head from its own Progress and Claims
after a manager script destroyed it; the owner has now read the reconstruction and confirmed it. The wording of that
reconstruction is attested, not inferred, and this task's Definition is no longer pending review.


<!-- Reconstructed 2026-11-11 from this task's own Plan, Progress and Claims after a manager script destroyed its
     head. The facts are the task's; the wording is the manager's and the owner should confirm it. -->

- **Assumptions and readings:** Two audiences read one file: contributors (what a task must contain, which gate to run)
  and the owner (how work is delegated, where a question goes). The first belongs in the repository and ships; the second
  is personal and does not. I read the ask as *move the second out, keep the first complete*, not *shorten the file*.
- **Questions asked:** the owner confirmed two things during the work, recorded in Progress: every contributor must create
  and maintain a harness task, and a second pass favouring scan-friendly, explicit instructions was approved.
- **Beyond the ask:** a professional would leave a **pointer** where the moved text was, so a contributor who looks in the
  root for delegation guidance finds one line saying where it went — a rule that moves without a signpost is a rule that
  gets reinvented.
- **Raw material:** `AGENTS.md`, `.agents/skills/evidence-discipline/SKILL.md`, `harness-local/AGENTS.md`, and
  `harness-local/agent-workflow/handoffs/agents-instruction-inventory.md` (the inventory this task built).
- **Method and tools:** inventory every instruction with its audience, compact the root, move personal coordination
  locally, then compare the result against the inventory and run the link and docs checks.
- **Independent proof:** the inventory's anchors still resolve (the task's own claim: 10/10 focused checks, root 199 →
  141 lines), `git diff --check` is clean, and `make verify-docs` passes on the final revision.
- **Rewritten ask:** "Give every instruction one home by audience: universal obligations in the root, personal
  coordination locally, with a signpost where a rule moved, and prove it by the inventory and the docs gate."

## Plan
1. Inventory universal, personal, and ambiguous instructions; ask before changing an unclear obligation.
2. Compact root guidance, move only personal coordination locally, and broaden evidence-skill invocation.
3. Compare the inventory to the result and run link checks and the docs gate.

## Progress
- 2026-11-11: Owner confirmed every contributor must create and maintain a harness task. Moved personal delegation to local instructions; kept the universal workflow in root and broadened the evidence skill trigger.
- 2026-11-11: Owner approved a second pass that favors scan-friendly, explicit instructions. Merged repeated alignment and gate guidance, fixed the task-creation order and stale references, and narrowed local document-location guidance to personal notes.

## Recall
### 2026-11-11T12:11:08+00:00 tooling: RULE-016, RULE-013, RULE-011, RULE-008, INBOX
<!-- `harness recall --domain D --for TASK-DK0001` appends one `### ` line per domain.
     The gate (check --fail-on-seam) requires a line per touched seam domain. -->

## Artifacts
- `AGENTS.md`, `.agents/skills/evidence-discipline/SKILL.md`
- Local: `harness-local/AGENTS.md`, `harness-local/agent-workflow/handoffs/agents-instruction-inventory.md`

## Claims
<!-- One row per claim. Every row needs a probe and a result. `not proved` is mandatory, even
     if it says "nothing beyond this row" - a claim without its negative is the defect this
     column exists to stop. `make audit-tasks` checks this file and every other.
     Legacy files still use the structured `- kind:` list below; both shapes are accepted. -->

| claim | probe | result | not proved |
|---|---|---|---|
| Universal task, invariants and gate anchors remain visible in root | Focused Python anchor checks and `harness-local/agent-workflow/handoffs/agents-instruction-inventory.md` | 10/10 focused checks pass; root 199 -> 141 lines | Anchor checks do not prove every nuance is preserved or that agents will read instructions |
| Tracked diff has no whitespace errors | `git diff --check -- AGENTS.md .agents/skills/evidence-discipline/SKILL.md` | pass | Does not check untracked local files or full docs gate |
| Docs gate is ready for review | `make verify-docs` before final condensation | blocked: checker calls TASK-DK0225 Independent proof unfilled even though it is answered | The answer starts with `(1)`, which `harness/bin/tasks.py` treats as a placeholder; remaining stages did not run and the final revision was not gated |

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
- `make verify-docs` fails on concurrent `TASK-DK0225`: its Independent proof is filled, but starts `(1)` and the placeholder check rejects every value starting `(`. Do not edit another agent's task. Its owner can rephrase it; the gate heuristic merits a separate fix.

## Terminal Status
- **Current state:** IN_PROGRESS; focused checks pass, docs gate blocked by a separate task.
- **Next action:** After the false placeholder blocker is resolved, run the docs gate on the final revision and update to READY_FOR_REVIEW.
- **PR:**
- **Merge commit:**

## Verification

``` bash
make verify-fast
```
