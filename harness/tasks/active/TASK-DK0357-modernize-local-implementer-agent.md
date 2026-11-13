---
id: TASK-DK0357
title: "Modernize local implementer agent profile"
owner: "Dhruv Khatod"
branch: ""
base: "b9868883d88f80470c7d726f885ebb8950db98c1"        # HEAD sha at task creation; the gate diffs base..HEAD
status: IN_PROGRESS
subproject: ""        # foundation | ingestion | composition | layout | onboarding
depends_on: []        # e.g. ["TASK-041"]
created: "2026-11-12"
updated: "2026-11-12"
---

## Goal

Revise the user's local-agent profile for reliable cross-project scouting and bounded implementation. Preserve the selected model and agent identity, and validate the revised profile against the installed launcher.

## Non-goals

Do not change the DeepSeek profile, repository product code, provider settings, or unrelated agent files. Do not require repository-specific paths in a global prompt.

## Definition
<!-- Read .agents/skills/be-ambitious/SKILL.md before you fill this in: the seven
     fields below are its output plus the four rules in AGENTS.md "Before you
     start", not a form to guess at. Fill it before Plan and do not start work
     until every field is answered. A task without a Definition is a request, not
     a task. Routine work still gets one line per field, plus one sentence saying
     why it is routine. -->
- **Assumptions and readings:** The owner named the local profile and wants scouting plus straightforward implementation across projects. Preserve its name and model; the owner later approved increasing its turn limit.
- **Questions asked:** The owner requested generic prompts and suggested ambition and evidence discipline. The named file is the local profile; do not change other agents without direction.
- **Beyond the ask:** Help the manager delegate safely without turning project-specific instructions into global assumptions or assuming optional tools and skills exist.
- **Raw material:** The live local profile, installed subagent launcher documentation and parser, project instructions, and the available skill definitions.
- **Method and tools:** Inspect the launcher, revise the profile, parse its frontmatter, and run a bounded read-only capability check if the local model is available.
- **Independent proof:** Confirm the launcher discovers the profile, required metadata is preserved, and an actual child can follow a project-neutral scout brief. Report untested behavior and unavailable tools honestly.
- **Rewritten ask:** Make the local agent a portable, evidence-led scout and bounded implementer that respects the receiving project's instructions, coordinates safely with its manager, and escalates nuanced work.

## Budget
- max_attempts: 3
- max_duration: 4h
- max_tool_calls: 50

## Exception policy
- on_verification_failure: retry_once_then_block
- on_seam_warning: recall_rules_then_continue
- on_budget_exhausted: block_with_incomplete_list

## Evidence plan
<!-- For non-trivial work, use evidence-discipline before implementation.
     Keep this proportional; for a mechanical task, say why it does not apply. -->

- **Consumer and outcome:** A manager dispatches the local agent in different repositories without inheriting this project's private paths or work practices.
- **Plausible failure:** The launcher caches an old profile, the selected model cannot run, or a skill/tool whitelist hides capabilities even though the prompt requests them.
- **Falsifier:** Inspect launcher parsing and run an actual read-only child if possible; verify behavior when optional skills or tools do not exist and do not claim unavailable capabilities.

## Plan
1. Verify the owner's pending answers and inspect the current profile and launcher.
2. Preserve profile identity and rewrite the instructions for portable scoped work.
3. Validate discovery and an independent read-only child; report any cache or capability limits.

## Progress
- 2026-11-12: The owner asked for a generic local scouting and simple-implementation profile and to reserve nuanced implementation for DeepSeek. Confirmed the five named delegate answers already exist; updated Qr1 and Qr2 with later status.
- 2026-11-12: Rewrote the global profile, preserving its current agent name `tielcoder-implementer`, model `splash/tiel-coder-35b`, thinking level and 30-turn cap. Removed the skills whitelist so the launcher can apply configured default discovery. Direct Node import of the launcher parser failed because Node forbids type stripping under `node_modules`; Ruby YAML parsing succeeded. A newly discovered temporary profile ran a read-only local child; it used `fffind`, read five requested project-instruction lines, and reported `codemode` and `ctx_execute` visible but did not call them. Removed the temporary profile. The already registered agent type may require session reload to pick up the new file.

- After two local scouts hit the 30-turn cap, the owner authorized changing the limit. Increased `max_turns` to 60 in the global profile; cached discovery requires a session reload and a fresh child check. This does not establish improved report accuracy.

## Recall
### 2026-11-12T21:04:55+00:00 tooling: RULE-016, RULE-013, RULE-011, RULE-008, INBOX
<!-- `harness recall --domain D --for TASK-DK0001` appends one `### ` line per domain.
     The gate (check --fail-on-seam) requires a line per touched seam domain. -->

## Artifacts
- `/Users/dkat/.pi/agent/agents/local-implementer.md` (global, outside the repository).
- `harness-local/answers.md` (current answers, local and untracked).

## Claims
<!-- One row per claim. Every row needs a probe and a result. `not proved` is mandatory, even
     if it says "nothing beyond this row" - a claim without its negative is the defect this
     column exists to stop. `make audit-tasks` checks this file and every other.
     Legacy files still use the structured `- kind:` list below; both shapes are accepted. -->

| claim | probe | result | not proved |
|---|---|---|---|
| The global profile retains its selected identity and model without tool or skill whitelists. | Ruby YAML parse of `/Users/dkat/.pi/agent/agents/local-implementer.md` | name `tielcoder-implementer`; model `splash/tiel-coder-35b`; `tools` and `skills` absent | Does not prove effective tools or behavior in an existing cached session. |
| A new local-agent profile can perform a read-only scout using the revised instructions. | `Agent` temporary type `tielcoder-profile-check`, report `d8bdf011-1671-41e` | Used `fffind` and read the requested five instruction lines; `codemode` and `ctx_execute` visible | Did not call those two tools, test implementation, or prove all project environments. |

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
- The currently registered agent type may retain its previous profile until the session reloads; avoid disrupting other active agents. The user's global profile is outside the repository and cannot be validated by repository-only CI.

## Terminal Status
- **Current state:** Profile written; focused configuration and live scout checks passed. Full repository gate has not run.
- **Next action:** Reload the session when safe and recheck the normal named agent; run the required repository gate before marking ready for review.
- **PR:** None.
- **Merge commit:** None.

## Verification

``` bash
make verify-fast
```
