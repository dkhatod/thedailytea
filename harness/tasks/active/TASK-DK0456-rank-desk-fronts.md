---
id: TASK-DK0456
title: "Rank desk fronts"
owner: "Dhruv Khatod"
branch: ""
base: "e9bf68e990be6b0124e539322d0868b6530e3add"        # HEAD sha at task creation; the gate diffs base..HEAD
status: NOT_STARTED
subproject: "composition"        # foundation | ingestion | composition | layout | onboarding
depends_on: ["TASK-DK0449", "TASK-DK0452", "TASK-DK0453"]        # e.g. ["TASK-041"]
created: "2026-11-21"
updated: "2026-11-21"
---

## Goal

The News briefing front prints a lead, a second and briefs within its minutes plus one line for what it left; the Watching front prints a screening room whose hero is the highest-value video with a still (not a sub-3-minute clip unless a favourite), with stills for every video that has one; the Long reads front prints an opener and fitted previews.

## Non-goals

No spreads (DK0458). No phone-specific design.

## Definition

- **Assumptions and readings:** ADR amendment 10 §7. The r10 draft shows a grid of equal briefs and a watch desk as a text list; YouTube facts state a thumbnail for 281 of 281 versions, so the stills are lost between facts and desk.
- **Questions asked:** The owner agreed the screening room without pictures is wrong and News must represent the set time.
- **Beyond the ask:** Diagnose the lost stills from the data first, then rank; compare each desk front with its `mixed.html` counterpart.
- **Raw material:** `flow/desks.py:225–320`, `flow/templates.py`, the live day's facts, `docs/mockups/curated-edition/mixed.html` spreads 2–4.
- **Method and tools:** Reproduce the missing stills with a producer-to-plan test; then rank within the ledger's minutes; review against the mockup.
- **Independent proof:** The judge's desk checks pass; the reviewer and owner compare live-day desk fronts with `mixed.html` side by side.
- **Rewritten ask:** Make each desk front rank its material within its minutes, restore video stills, and match the mockup's hierarchy.

Spec: `docs/adr/0088-amendment-10-the-edited-paper.md`. Plan and order: `harness-local/agent-workflow/r11-edited-paper-plan.md`.

## Budget
- The manager sets a proportionate budget and reviews scope, time, and cost as work proceeds.

## Exception policy
- on_verification_failure: retry_once_then_block
- on_seam_warning: recall_rules_then_continue

## Evidence plan

- **Consumer and outcome:** The reader looking at a desk front.
- **Plausible failure:** Stills come back in the plan but are refused at render (image fetch, aspect).
- **Falsifier:** Check the rendered screenshot for the hero still, not only the plan.

## Plan

1. Make the active Watching program (`flow/deskflow.py:108–117` → `_watch_program`, `program.py:109–140`) give every slate item that passes the shared `has_still` rule a still, with a text row only for a refusal. First, a producer-to-plan test: two videos with distinct thumbnails must print two picture primitives tied to their items.
2. Marquee choice (`program.py:61–70`): take the highest-value item with a usable landscape still, not only the first item; do not make a sub-3-minute clip the hero unless it is a favourite.
3. Decide on the unused `pictures_in`/`watch_arrangement` path in `flow/desks.py`: reuse it if it fits the page, else delete it (rule 4: do not write it twice).
4. Rank the briefing and Long reads fronts within ledger minutes (after DK0449).
5. Shoot and compare with `mixed.html` spreads 2–4.

## Progress

- 2026-11-21: Created from the r11 plan.
- 2026-11-21: Stills lane diagnosis (`harness-local/agent-workflow/evidence/r11-stills/trace.md`, 26 selected Watching members on the heavy and live days). The facts keep the stills (320×180). The current composition never calls `pictures_in`/`watch_arrangement`. Watching goes to `_watch_program`, which prints every non-marquee item as a text-only slate by design, and checks only the first item for the marquee. Separate facts bug: the beacon rule matches `/tr` inside a YouTube video id and drops that still. That fix goes to DK0450, with a regression for an id that starts with `tr` and a preserve test for a real tracking path. The draft bundles cannot attribute the historical losses item by item, because they do not keep the facts.

## Recall
### 2026-11-21T16:48:37+00:00 composition: RULE-006, INBOX, INBOX, INBOX, INBOX
<!-- `harness recall --domain D --for TASK-DK0001` appends one `### ` line per domain.
     The gate (check --fail-on-seam) requires a line per touched seam domain. -->

## Artifacts

- `docs/adr/0088-amendment-10-the-edited-paper.md`
- `harness-local/agent-workflow/r11-edited-paper-plan.md`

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
