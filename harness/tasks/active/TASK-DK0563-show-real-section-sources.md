---
id: TASK-DK0563
title: "Show real section sources and main source controls"
owner: "Dhruv Khatod"
branch: ""
base: "5b8c59bb5cc52e367539b5ac30d0aa94b16fee36"        # HEAD sha at task creation; the gate diffs base..HEAD
status: IN_PROGRESS
subproject: ""        # foundation | ingestion | composition | layout | onboarding
depends_on: []        # e.g. ["TASK-041"]
created: "2026-12-06"
updated: "2026-12-06"
---

## Goal

Show the sources the paper actually files under each section. Add Substack as a main section and place add-source controls only on main sections.

## Non-goals

Do not turn automatic filing into persistent explicit assignments or run repository gates.

## Definition
- **Assumptions and readings:** Actual filing includes automatic matching and explicit assignment. Automatic labels must not imply an override.
- **Questions asked:** Owner chose Substack as a main section, add controls on top-level sections only, and display actual automatic filing without converting it to explicit assignments. Substack posts print once under Substack by default; explicit source assignments still win.
- **Beyond the ask:** The settings outline and the edition use the same filing facts, scoped to the selected paper, without a second guessed classifier.
- **Raw material:** The reported account's paper, its actual source records, section assignment logic, edition contributors, and settings consumers.
- **Method and tools:** Reproduce the real account; trace data across backend and frontend; test an independently falsifiable mismatch before changing behavior.
- **Independent proof:** Targeted tests for automatic and explicit filing and two-paper isolation, plus real settings and edition browser checks. No gates per owner instruction.
- **Rewritten ask:** Make the outline truthful to source filing, add a first-class Substack section, and put contextual source addition at the main-section level.

## Budget
- The manager sets a proportionate budget and reviews scope, time, and cost as work proceeds.

## Exception policy
- on_verification_failure: retry_once_then_block
- on_seam_warning: recall_rules_then_continue

## Evidence plan
<!-- For non-trivial work, use evidence-discipline before implementation.
     Keep this proportional; for a mechanical task, say why it does not apply. -->

- **Consumer and outcome:** The selected paper settings and next edition agree about its source filing.
- **Plausible failure:** UI guesses membership differently than the composer or leaks sources across papers.
- **Falsifier:** Compare settings to real composition on two papers, automatic and explicit assignments, and test new section and add targets.

## Plan
1. Derive source display from the same per-item decisions as composition; preserve explicit versus observed provenance.
2. Add a data-driven Substack section and main-section source controls with focused failing tests first.
3. Verify the real paper and another scoped paper; record evidence without a gate.

## Progress
- 2026-12-06: Reproduced 19 automatically filed sources and misleading empty labels on the owner paper. Section assignment is per item; one source may file in several sections.
- 2026-12-06: Owner selected a top-level Substack section, top-level-only Add source controls, and truthful automatic filing without persistent overrides. The focused SSR test failed before the control change and all eight render tests then passed; Svelte autofixer reported no issues.
- 2026-12-06: More titles must share the same reader/platform action contract as other titles (tracked in TASK-DK0562).

- 2026-12-06: Owner approved a generic platform claim with explicit assignment first. Added a source-plugin fact, style claim, Substack row, and version 13 migration of the versioned magazine fragments; ADR-0143 is draft. Focused source/facts/contract tests pass, including a data-only second consumer. This is not yet proved in the real server or committed.
- 2026-12-06: In the reported reader, an observed source no longer sits beside the misleading empty-assignment message, and nested topic rows no longer expose Add source. Need show current automatic sources without claiming that a last-edition observation is a current assignment.

- 2026-12-06: Owner says not to support old development editions. Regenerate instead of adding migration or compatibility machinery.

- Owner decision: Main sections own source addition. Individual items can be automatically filed to subsections; distinguish explicit assignments from observed placements.

- Settings night-mode defect: the redesigned cards hard-coded a light background while inheriting night ink, and the rail used a night-inverted coffee background with fixed light labels. The settings surface now pairs card and selected-control colors and keeps the rail dark. The scoped source manager retains its own light surface. Focused unit checks pass. Browser proof is pending: baseline attempts encountered a missing Playwright browser and an outdated fake API without the desk endpoint; both test setup issues were addressed.

- Browser runs j108–j110 passed contrast checks but visual review showed the appearance provider could override the test’s day selection; those runs do not prove both appearances. The test now waits for startup and asserts the two surfaces differ. j111 passes; the day and night screenshots were inspected at 100% and show distinct, legible settings with a dark rail. The native time control was then updated to use the night color scheme; j112 passed on that final revision. The 100% night screenshot confirms the native time icon is legible. The temporary Chrome configuration was removed. Svelte check reported 0 errors; 25 focused settings unit tests passed. A second browser run also passed; its reporter did not retain screenshots, so the final run writes them for visual review.

## Recall
### 2026-12-06T21:57:35+00:00 composition: RULE-006, INBOX, INBOX, INBOX, INBOX
### 2026-12-06T21:57:35+00:00 frontend: RULE-010, RULE-009, INBOX, INBOX, INBOX
<!-- `harness recall --domain D --for TASK-DK0001` appends one `### ` line per domain.
     The gate (check --fail-on-seam) requires a line per touched seam domain. -->

## Artifacts
- <PR URL, migration files, ADR links>

## Claims
<!-- One row per claim. Every row needs a probe and a result. `not proved` is mandatory, even
     if it says "nothing beyond this row" - a claim without its negative is the defect this
     column exists to stop. `make audit-tasks` checks this file and every other.
     Legacy files still use the structured `- kind:` list below; both shapes are accepted. -->

| claim | probe | result | not proved |
|---|---|---|---|
| <one sentence a reader would recognise> | `<exact command>` or `path/to/artifact.json` -> `<field>` | <the number or the pass count> | <what this does not cover> |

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
