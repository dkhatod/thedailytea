---
id: TASK-DK0533
title: "Document current composition decisions and integration boundaries"
owner: "Dhruv Khatod"
branch: ""
base: "f9051d3d1fc3c765d156f63750d1ad18fa442359"        # HEAD sha at task creation; the gate diffs base..HEAD
status: BLOCKED
subproject: "composition"        # foundation | ingestion | composition | layout | onboarding
depends_on: []        # e.g. ["TASK-041"]
created: "2026-12-02"
updated: "2026-12-02"
---

## Goal

Correct the current composition guide and document the traced editorial, picture and reader boundaries. Give contributors a compact source map and distinguish shipped behavior from unverified findings.

## Non-goals

Do not change runtime code, tests, historical ADR decisions or other contributors' work. Do not claim a static suspicion is a reproduced defect.

## Definition
<!-- Read .agents/skills/be-ambitious/SKILL.md before you fill this in: the seven
     fields below are its output plus the four rules in AGENTS.md "Before you
     start", not a form to guess at. Fill it before Plan and do not start work
     until every field is answered. A task without a Definition is a request, not
     a task. Routine work still gets one line per field, plus one sentence saying
     why it is routine. -->
- **Assumptions and readings:** Update shared product documentation only for behavior traced in this investigation. Keep presentation and unproved hypotheses local.
- **Questions asked:** The owner asked for an extensive cold-agent brief and then requested documentation updates for any findings. Focus on the current curated engine.
- **Beyond the ask:** Identify false confidence at the service-to-editor and ADR-to-code boundaries. Give agents a short map to the real decision owners.
- **Raw material:** Current service, repository, editor, flow, image and reader code; current docs and ADR status; existing tests.
- **Method and tools:** Trace callers and contracts. Correct current guides in place and link to a compact decision reference. Do not duplicate long source documentation.
- **Independent proof:** Check every new code path and run the docs gate. State that static checks do not prove reader behavior.
- **Rewritten ask:** Document the current engine and related integration boundaries accurately and concisely so a cold contributor can trace decisions and evidence.

## Budget
- The manager sets a proportionate budget and reviews scope, time, and cost as work proceeds.

## Exception policy
- on_verification_failure: retry_once_then_block
- on_seam_warning: recall_rules_then_continue

## Evidence plan
<!-- For non-trivial work, use evidence-discipline before implementation.
     Keep this proportional; for a mechanical task, say why it does not apply. -->

- **Consumer and outcome:** A contributor follows a decision from product service inputs to the current editor, page and reader contracts.
- **Plausible failure:** The guide attributes an editor capability to the production caller, or repeats an obsolete ADR as current behavior.
- **Falsifier:** Compare each documented input and decision to its current caller and code. Check referenced paths and run the docs gate.

## Plan
1. Reconcile current guide claims with the service and decision paths.
2. Add a concise navigable reference for article cuts, story relationships and picture processing where current guides lack detail.
3. Check paths, review the diff and run the documentation gate.

## Progress
- 2026-12-02: The owner requested broader documentation from the presentation scout. Keep product docs separate from the local briefing.

## Recall
### 2026-12-02T20:17:44+00:00 composition: RULE-006, INBOX, INBOX, INBOX, INBOX
<!-- `harness recall --domain D --for TASK-DK0001` appends one `### ` line per domain.
     The gate (check --fail-on-seam) requires a line per touched seam domain. -->

## Artifacts
- `docs/composition-engine.md`: corrects production editor inputs and links the reference.
- `docs/composition-engine-decisions.md`: traces editorial and picture decisions.
- `docs/README.md`: indexes the reference.

## Claims
<!-- One row per claim. Every row needs a probe and a result. `not proved` is mandatory, even
     if it says "nothing beyond this row" - a claim without its negative is the defect this
     column exists to stop. `make audit-tasks` checks this file and every other.
     Legacy files still use the structured `- kind:` list below; both shapes are accepted. -->

| claim | probe | result | not proved |
|---|---|---|---|
| The production input description matches the inspected service constructor. | `backend/app/services/curated_compose.py` -> `CuratedComposeService._edition` | Static inspection confirms default preset, no favourites and the stated history and source inputs. | No runtime compose or profile-setting test was run. |
| The decision reference names existing code and documents. | Python path and markdown-link check on `docs/composition-engine-decisions.md` | 31 source paths and 3 Markdown links exist. | Path existence does not prove that every path was executed. |
| The docs-only review gate was attempted twice. | `uv run harness/bin/harness.py task update TASK-DK0533 --status READY_FOR_REVIEW --docs-only` | Failed both times: repository-wide scrub reported 20 findings in other files. | The gate did not pass; no product, model or browser behavior is proved. |
| Harness tests pass independently. | `uv run pytest harness/tests -q` | 169 passed. | Does not clear the scrub blocker. |
| This task's seam check passes. | `uv run harness/bin/harness.py check --task TASK-DK0533 --fail-on-seam` | Passed; no task seam touches detected. | The repository-wide check has a broader scope. |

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
- The docs-only gate fails on 20 repository-wide scrub findings in existing files outside this task. Other contributors own those files; do not modify them without coordination.

## Terminal Status
- **Current state:** Blocked. The docs-only gate failed twice at the repository-wide scrub.
- **Next action:** Resolve the unrelated scrub findings with their owners, then rerun the docs-only gate.
- **PR:** Not requested.
- **Merge commit:** Not requested.

## Verification

``` bash
make verify-docs
```
