---
id: TASK-DK0452
title: "Group items into stories"
owner: "Dhruv Khatod"
branch: ""
base: "e9bf68e990be6b0124e539322d0868b6530e3add"        # HEAD sha at task creation; the gate diffs base..HEAD
status: NOT_STARTED
subproject: "composition"        # foundation | ingestion | composition | layout | onboarding
depends_on: ["TASK-DK0449", "TASK-DK0451"]        # e.g. ["TASK-041"]
created: "2026-11-21"
updated: "2026-11-21"
---

## Goal

The editor groups items from different sources into stories with a conservative lexical match (precision ≥ 0.95 on a hand-labelled pair set), scores each story once, prints its principal once with one 'Also covered' line for the other members, and the judge finds no story printed twice on any corpus day.

## Non-goals

No embeddings or new dependency. No merging within one source beyond today's `dedup.py`.

## Definition

- **Assumptions and readings:** ADR amendment 10 §4. The live day prints the air-traffic story about five times across desks.
- **Questions asked:** The owner agreed 'no repeats'; the story-level reading was delegated and is recorded in the ADR.
- **Beyond the ask:** Use coverage across sources as an importance signal, as an editor would, and show the reader the grouping.
- **Raw material:** Item titles, decks and dates of every corpus day; `editor/dedup.py`, `editor/signals.py`, `editor/desk_plan.py`.
- **Method and tools:** Label same-story pairs from the corpus days; token-set match with distinctive-token weighting and a 72 h window; tune the threshold for precision first.
- **Independent proof:** Precision ≥ 0.95 and recall reported on the labelled pairs; the judge's repeat check passes; the reviewer confirms no hidden distinct story on the live day.
- **Rewritten ask:** Group cross-source items into stories conservatively, print each story once with its other sources on one line, and prove precision on labelled pairs.

Spec: `docs/adr/0088-amendment-10-the-edited-paper.md`. Plan and order: `harness-local/agent-workflow/r11-edited-paper-plan.md`.

## Budget
- The manager sets a proportionate budget and reviews scope, time, and cost as work proceeds.

## Exception policy
- on_verification_failure: retry_once_then_block
- on_seam_warning: recall_rules_then_continue

## Evidence plan

- **Consumer and outcome:** Desk selection, the cover's picks, and the reader's 'Also covered' line.
- **Plausible failure:** Two different stories that share a name ('Nvidia') merge and one disappears.
- **Falsifier:** The labelled set includes same-entity different-story pairs; each must stay apart.

## Plan

1. Label pairs; write the matcher and its precision test.
2. Add stories to the editorial plan (schema version), with `Reason(editor, story_member)`.
3. Print the 'Also covered' line; flip the judge's repeat check.
4. Dedup requirement from Labels: an AniList catalog record seen from two accounts (for example the same season on two users' lists) is one record. Collapse it in `editor/dedup.py` by canonical record id, not as a story (`harness-local/corpus/labels/anilist_dupes.jsonl`).

## Progress

- 2026-11-21: Created from the r11 edited-paper plan after the r10 draft review. Not started.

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
