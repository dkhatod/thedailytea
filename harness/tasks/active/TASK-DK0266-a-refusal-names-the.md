---
id: TASK-DK0266
title: "A refusal names the candidate it refused"
owner: "Dhruv Khatod"
branch: ""
base: "a23a9c6f42750a3e0febc8a97fb46e228130578a"        # HEAD sha at task creation; the gate diffs base..HEAD
status: NOT_STARTED
subproject: "composition"        # foundation | ingestion | composition | layout | onboarding
depends_on: []        # e.g. ["TASK-041"]
created: "2026-11-11"
updated: "2026-11-11"
---

## Goal

`look.unmet` tells the truth about the decision it refuses. Done means three things: (1) the reason names **the
candidate the capability check refused**, with that candidate's own `missing`/`has`, beside `requested` and the role's
`adjusted_from`; (2) a **block-level** refusal says the block refused and names the item that caused it, so a placement
never claims a lack belonging to its neighbour; (3) `LOOKS["tile"].needs` includes `title`, as ADR-0078 §1 states and a
caption implies.

## Non-goals

No change to which look a page prints, beyond the `tile` requirement's own consequence. No new reason code
(`look.unmet` stays), no suitability work (`DK0250`), no drawing path.

## Definition
<!-- Read .agents/skills/be-ambitious/SKILL.md before you fill this in: the seven
     fields below are its output plus the four rules in AGENTS.md "Before you
     start", not a form to guess at. Fill it before Plan and do not start work
     until every field is answered. A task without a Definition is a request, not
     a task. Routine work still gets one line per field, plus one sentence saying
     why it is routine. -->
- **Assumptions and readings:** A reviewer reproduced `{look: "tile", missing: ["body"], has: ["art","title"]}` for a
  block whose lead role had changed the candidate to `story` — the subject and the evidence described different
  candidates — and `{missing: ["art"], has: ["title"]}` on an item that *has* art, because a block-level intersection was
  reported as each placement's fact. Both are class 1 (two authors) and class 2 (unbound claim): the record speaks for a
  decision it was not taken under.
- **Questions asked:** the reviewer asked for either the implementation or the ADR to move; Q106 decided per case. Here
  the implementation moves, because the ADR's three-way record is what a reader and a critic need.
- **Beyond the ask:** a professional would make the refusal **self-describing**: `requested`, `adjusted_from`, `look`,
  `missing`, `has`, and `subject` (item or block+item) are enough for a reviewer to re-derive the decision without
  reading the code. That is the same standard as `{kind, code, params}` everywhere else.
- **Raw material:** `looks.py` (`resolve_look`, `Resolution`, `LOOKS["tile"]`), `capability.py` (`unmet`, `look_fields`),
  `arrange.resolve_block` (the block runs), `walk_state.presented` (the frozen record), the register row for `look.unmet`,
  and the reviewer's two reproductions with their exact JSON.
- **Independent proof:** three falsifiers, red-before: (1) an explicit `tile` block with one artful and one artless video
  on a page whose role pins `story` → the refusal's `look` is `story`, `requested` is `tile`, `adjusted_from` is `tile`,
  and `missing` is `["body"]`; (2) a media block where only the artless item caused the refusal → the artful placement's
  reason has `subject: {kind: "block", …, item: <artless>}`, never `missing: ["art"]` about itself; (3) a `tile` request on
  an item with art and no title is refused naming `title`.
- **Rewritten ask:** "Make the refusal describe the decision it refused: name the candidate, keep the reader's request and
  the role's adjustment beside it, say when the subject is the block and which item caused it, and let `tile` require the
  title it prints."

## Budget
- max_attempts: 3
- max_duration: 4h
- max_tool_calls: 50

## Exception policy
- on_verification_failure: retry_once_then_block
- on_seam_warning: recall_rules_then_continue
- on_budget_exhausted: block_with_incomplete_list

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
