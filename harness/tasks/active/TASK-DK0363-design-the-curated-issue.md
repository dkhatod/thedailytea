---
id: TASK-DK0363
title: "Design the curated issue engine"
owner: "Dhruv Khatod"
branch: ""
base: "dd9c10d3c35ee13e019cf50be4090759b13019b8"        # HEAD sha at task creation; the gate diffs base..HEAD
status: IN_PROGRESS
subproject: "composition"        # foundation | ingestion | composition | layout | onboarding
depends_on: []        # e.g. ["TASK-041"]
created: "2026-11-13"
updated: "2026-11-13"
---

## Goal

The owner approves a written design for a new procedural curated-edition engine in `docs/curated-edition-design.md`: part one (feel, edition shape, reader choices, selection) and part two (look and layout).

## Non-goals

No product code, no contract or setting change, no ADR, and no edit to the earlier composition designs. Docs only.

## Definition
<!-- Read .agents/skills/be-ambitious/SKILL.md before you fill this in: the seven
     fields below are its output plus the four rules in AGENTS.md "Before you
     start", not a form to guess at. Fill it before Plan and do not start work
     until every field is answered. A task without a Definition is a request, not
     a task. Routine work still gets one line per field, plus one sentence saying
     why it is routine. -->
- **Assumptions and readings:** The owner asked for a new direction that is not derived from the earlier composition docs. I read that as: start from the feel, keep only the hard invariants, and do not read code.
- **Questions asked:** What felt curated (a self-curating magazine that is fun and cleanly laid out). The sitting (reader-configurable, five minutes to a weekend). Few done well or all made small (both: the reader must not miss things, and curation matters). What they reach for first (favourite creators, followed series, an interesting title, the day's mood). A model now or later (later; simple and swappable now).
- **Beyond the ask:** Plan the edition whole before any page, as a magazine does; price items in minutes so a sitting is a real budget; keep an owner-marked answer key so the selector has an outside judge.
- **Raw material:** The owner's own statements in the session, and the hard invariants in `AGENTS.md`.
- **Method and tools:** The brainstorming skill: one question at a time, play back, then a written design that a builder reads cold.
- **Independent proof:** The owner's markup of the document. A cold read as a builder for unanswered questions.
- **Rewritten ask:** Define what curated feels like, then design a flexible procedural engine that produces it from mixed sources without a language model, with a seam for a later decision model.

## Budget
- The manager sets a proportionate budget and reviews scope, time, and cost as work proceeds.

## Exception policy
- on_verification_failure: retry_once_then_block
- on_seam_warning: recall_rules_then_continue

## Evidence plan
<!-- For non-trivial work, use evidence-discipline before implementation.
     Keep this proportional; for a mechanical task, say why it does not apply. -->

- **Consumer and outcome:** The owner, then a builder who plans from the document without the conversation.
- **Plausible failure:** The document records a writer's suggestion as an owner decision.
- **Falsifier:** Each decision carries an `(owner)` or `(proposed)` mark; the owner checks the marks.

## Plan
1. Write part one from the conversation and get the owner's markup.
2. Explore the look and layout with the owner and write part two.
3. Gate as docs-only.

## Progress
- 2026-11-13: Owner asked for a fresh direction. Part one written to `docs/curated-edition-design.md` and handed to the owner for markup. Part two not started.
- 2026-11-13: Owner added the casual and power reader concern (design §6.1) and asked for browser mockups from two DeepSeek implementers. Manager wrote the shared fictional fixture `docs/mockups/curated-edition/material.js` and the brief `harness-local/agent-workflow/handoffs/DK0363-mockup-brief.md`. Lanes: `quiet.html` and `vivid.html`. No output reviewed yet.
- 2026-11-13: Both lanes reported. Manager viewed the Morning tea preset of each at 1440 wide in headless Chrome; both render from the fixture. Manager did not rerun the delegates' phone-width, Weekend, reader-view or count checks. Delegates raised three design gaps: how "N minutes more" is derived, what a non-article rundown line opens, and that a favourite belongs to a creator, not an item. Awaiting owner review.
- 2026-11-13: Owner ruled that the edition is pages, not a web page, and that unexplained air is a defect (design §5.4). A read-only DeepSeek scout wrote `harness-local/agent-workflow/codebase-map-dk0363.md`. Manager confirmed five of its claims by grep (no plugin writes a length; the composer reads a length key that youtube does not write; anilist episode number is not a typed field; print hides the paged surface; the page component measures nothing) and recorded the facts in design §11. The scout did not read `docs/extension-seams.md`.
- 2026-11-13: Four DeepSeek lanes built paged mockups. Manager viewed every Weekend spread of `paged-feature.html` and selected spreads of the other three at 1440 wide. Owner chose the magazine form and its back-page rundown. Manager found five defects in `paged-feature.html` that its own checks passed (listed in `docs/mockups/curated-edition/README.md`). Design §12 (page kit) drafted. Round three briefed to one DeepSeek implementer. Owner preferences recorded in the handoff: DeepSeek subagents only, token efficiency, docs and briefs sufficient for another agent.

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
- **Current state:** Part one of the design is written and agreed in conversation. Part two (the page kit, design §12) is a draft. Three mockup rounds: round one rejected, round two's magazine chosen as the base, round three (`magazine.html` and the shared `check.mjs`) built; `node check.mjs magazine.html` reports 0 failures (manager reran it); manager viewed Weekend pages 1 to 6 and Morning tea pages 1 to 4 and listed five remaining defects in the mockups README; the owner has not reviewed it. Nothing committed; no gate run.
- **Next action:** Follow `harness-local/agent-workflow/handoffs/2026-11-13-curated-edition.md` "The next steps": review round three, iterate to an approved mockup, design the phone page, then write the implementation plan against the codebase map.
- **PR:** None.
- **Merge commit:** None.

## Verification

``` bash
make verify-fast
```
