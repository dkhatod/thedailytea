---
id: TASK-DK0064
title: "Separate personal agent workflow from shared design guidance"
owner: "Dhruv Khatod"
branch: ""
base: "596aa98c1488816347c0ba48587cb4d4bf5de13c"
status: BLOCKED
subproject: ""
depends_on: []
created: "2026-10-29"
updated: "2026-10-29"
---

## Goal
Keep shared AGENTS.md tool-neutral, move personal delegation preferences into optional ignored harness-local/AGENTS.md, and state the shared Apple-polish/Notion-warmth/personalization direction in actionable terms.

## Non-goals
No application changes, agent-profile/model changes, automatic reviewer pipeline, new dependencies, index manipulation, or committing another task's staged migration.

## Definition
- **Beyond the ask:** Preserve general production-quality requirements and existing local files; absence of the optional local file must not block another teammate.
- **Raw material:** Current AGENTS.md, git index/worktree state, harness README local-directory contract, and the user's explicit design direction.
- **Method and tools:** Inspect existing paths, use targeted text edits, move personal policy into a local file, and make shared policy explicitly tool-neutral.
- **Independent proof:** Executable document assertions check policy separation, optional loading, local gitignore status and preserved engineering constraints; run the harness gate.
- **Rewritten ask:** Relocate the custom Pi/delegation policy into an optional personal file and retain shared production/design guidance without prescribing the team's tools.

## Budget
- max_attempts: 3
- max_duration: 4h
- max_tool_calls: 50

## Exception policy
- on_verification_failure: retry_once_then_block
- on_seam_warning: recall_rules_then_continue
- on_budget_exhausted: block_with_incomplete_list

## Plan
1. Confirm optional local path and preserve the existing staged migration.
2. Relocate personal routing/reuse instructions; add shared product design principles.
3. Verify document contracts, whitespace and harness gate; record results.

## Progress
- 2026-10-29: User explicitly requested local-only tool preferences and shared design guidance. Confirmed harness-local/ is ignored and no existing harness-local/AGENTS.md was found.

## Recall
### 2026-10-29T19:43:31+00:00 tooling: RULE-013, RULE-011, RULE-008, INBOX, INBOX

## Artifacts
- AGENTS.md
- harness-local/AGENTS.md (personal, ignored)

## Claims
- kind: criterion_met
  criterion: Shared policy is tool-neutral and local preferences are optional.
  evidence: Executable assertions confirmed no Pi role/API/budget identifiers in AGENTS.md, optional missing-file wording, and ignored harness-local/AGENTS.md containing the moved preferences.
- kind: criterion_met
  criterion: Design direction is actionable without changing product behavior.
  evidence: AGENTS.md covers Apple-like polish, Notion-like coziness, reversible user-controlled personalization, HCI personas, accessibility and preserved newspaper identity.
- kind: command_ran
  command: make verify-fast
  result: exit 0; svelte-check 0 errors and 0 warnings; log harness-local/scratch/agent-policy-verify-fast.log.
- kind: command_ran
  command: git diff --check
  result: exit 0.

## Blockers
- Full review gate did not pass: first attempt exceeded the 240s tool budget; saved retry log reports Playwright could not start because http://localhost:4173 was already in use. No running gate remains. Backend/harness and Vitest results in that log passed, but there is no E2E pass for this attempt. Log: harness-local/scratch/agent-policy-task-gate.log.
- User reports full verification takes about eight minutes and asks to discuss a less expensive verification workflow. No gate-policy or test-script changes approved or made yet.

## Terminal Status
- **Current state:** BLOCKED on full-gate completion; document changes and verify-fast passed before the interrupted gate.
- **Next action:** Agree on verification policy and remove redundant work; resolve the preview-port conflict without killing an unrelated server. No PR or commit requested; preserve existing migration/notebook changes.
- **PR:** none requested
- **Merge commit:** none

## Verification

```bash
make verify-fast
```
