---
id: TASK-DK0364
title: "Expire the previous composition documentation"
owner: "Dhruv Khatod"
branch: ""
base: "dd9c10d3c35ee13e019cf50be4090759b13019b8"        # HEAD sha at task creation; the gate diffs base..HEAD
status: IN_PROGRESS
subproject: "composition"        # foundation | ingestion | composition | layout | onboarding
depends_on: []        # e.g. ["TASK-041"]
created: "2026-11-14"
updated: "2026-11-14"
---

## Goal

Every document that describes the previous composition direction is archived or carries an expiry banner, `docs/README.md` leads with the current direction, no link is newly broken, and `make verify-docs` gives the same result as before the change.

## Non-goals

No code, test, script or `harness.toml` change. No rewrite of document content. No deletion. Old mockups and studies are out of scope. ADR-0068, ADR-0070 and ADR-0085 are left for rehoming.

## Definition
<!-- Read .agents/skills/be-ambitious/SKILL.md before you fill this in: the seven
     fields below are its output plus the four rules in AGENTS.md "Before you
     start", not a form to guess at. Fill it before Plan and do not start work
     until every field is answered. A task without a Definition is a request, not
     a task. Routine work still gets one line per field, plus one sentence saying
     why it is routine. -->
- **Assumptions and readings:** The owner said "I want to expire" and gave permission for subagents to expire the documentation. I read that as: make the old documents unmistakably old and move them out of the way, without losing the record. This is routine docs work with one risk: gates that read docs.
- **Questions asked:** Keep or expire `paper-north-star.md` (expire). Archive or delete (owner: do as you see fit; I chose archive, because a harness check requires cited ADR files to exist and no link checker exists).
- **Beyond the ask:** A front door in `docs/README.md` that leads with the current direction, so the expiry changes what an agent reads first.
- **Raw material:** `harness-local/agent-workflow/docs-inventory-dk0363.md` (154 files classed by a scout; the manager read the `docs/*.md` table), and design §13.
- **Method and tools:** `git mv` to `docs/archive/`, banners in place for ADRs, a link check and `make verify-docs` before and after.
- **Independent proof:** The link check and `make verify-docs`, each compared with its own baseline.
- **Rewritten ask:** Archive or banner every document of the previous composition direction, re-point the links, and prove that no gate or link is newly broken.

## Budget
- The manager sets a proportionate budget and reviews scope, time, and cost as work proceeds.

## Exception policy
- on_verification_failure: retry_once_then_block
- on_seam_warning: recall_rules_then_continue

## Evidence plan
<!-- For non-trivial work, use evidence-discipline before implementation.
     Keep this proportional; for a mechanical task, say why it does not apply. -->

- **Consumer and outcome:** An agent that opens `docs/` meets the current direction first and cannot mistake an old document for a current one.
- **Plausible failure:** A moved file that a check, a script or a live instruction names by path.
- **Falsifier:** `make verify-docs` and a link check, each run before and after; a kept document's links must still resolve.

## Plan
1. One DeepSeek delegate works from `harness-local/agent-workflow/handoffs/DK0364-docs-expiry-brief.md`.
2. The manager checks the moves, the banners and both before-and-after results.
3. The manager rewords the live instructions that still cite an expired document, then gates as docs-only.

## Progress
- 2026-11-13: Owner ruled expire and gave permission. Delegate dispatched.
- 2026-11-13: Delegate reported: 7 design docs moved to `docs/archive/`, 58 ADRs and 18 design docs bannered in place (each of the 18 is named by a script, a test, a code comment or `harness.toml`), 8 split notes, `docs/README.md` rewritten as the front door. Manager confirmed by inspection: the archive holds the 7 files, 82 files carry the banner, ADR-0068, 0070 and 0085 have no diff, the README leads with the current direction, and no file outside `docs/` changed. Manager did not rerun the delegate's link check or `make verify-docs`; the delegate reports both unchanged from baseline (46 broken links before and after; verify-docs fails before and after on other tasks' Definition fields). Open: 14 live references that still cite an expired or partly expired document, listed in the delegate's report, need rewording or code changes and are not docs-only.

## Recall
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
