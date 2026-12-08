---
id: TASK-DK0470
title: "Read repeated pictures as the author's section dividers"
owner: "Dhruv Khatod"
branch: ""
base: "e8cf6de7ee816f2e005125854674441e06ce4c74"        # HEAD sha at task creation; the gate diffs base..HEAD
status: NOT_STARTED
subproject: ""        # foundation | ingestion | composition | layout | onboarding
depends_on: []        # e.g. ["TASK-041"]
created: "2026-11-23"
updated: "2026-11-23"
---

## Goal

Every copy of a picture repeated in one body becomes a recorded edit and an author section break (a `divider` body block with no content); a picture in three or more posts of one source is removed as source furniture; a divider band becomes a break; flows print the break as a centred accent ornament and breaks score it first. No SCHEMA_VERSION bump.

## Non-goals

No font, frontend renderer or SCHEMA_VERSION change; no change to another lane's `sections.py`, fronts, or contract numbers; no sealed-corpus work; no commit.

## Definition
<!-- Read .agents/skills/be-ambitious/SKILL.md before you fill this in: the seven
     fields below are its output plus the four rules in AGENTS.md "Before you
     start", not a form to guess at. Fill it before Plan and do not start work
     until every field is answered. A task without a Definition is a request, not
     a task. Routine work still gets one line per field, plus one sentence saying
     why it is routine. -->
- **Assumptions and readings:** <what you assumed, and the interpretations you
  saw; say why you chose this one>
- **Questions asked:** <the questions you put to the owner and the answers you
  got; write "none needed — one reasonable approach" when the ask was specific>
- **Beyond the ask:** <what a top professional in this field would do here that
  the requester is not asking for>
- **Raw material:** <the rawest sources to work from — spec sections, invariants,
  a failing repro, real data — not a digest or summary of them>
- **Method and tools:** Red-first synthetic tests of cleaned/build_facts/state_breaks/body_items; corpus probes with memguard; targeted pytest under the memory guard.
- **Independent proof:** <what, other than the agent or the requester, would
  show the result is right>
- **Rewritten ask:** <the request restated to ask for exactly the above>

## Budget
- The manager sets a proportionate budget and reviews scope, time, and cost as work proceeds.

## Exception policy
- on_verification_failure: retry_once_then_block
- on_seam_warning: recall_rules_then_continue

## Evidence plan
<!-- For non-trivial work, use evidence-discipline before implementation.
     Keep this proportional; for a mechanical task, say why it does not apply. -->

- **Consumer and outcome:** `ItemFacts.body` holds a content-free divider at every author break; `state_breaks` prefers it; the printed plan carries an accent text ornament and no picture.
- **Plausible failure:** Repeated icons become hundreds of breaks; a divider becomes an empty column top/bottom; a lead divider is promoted as a lead picture; cross-post furniture is treated as an author break; `⁂` prints as an unknown-glyph substitute.
- **Falsifier:** Synthetic bodies for each failure class; corpus counts before/after; assert the printed primitive's text and tone, plus no divider at the first or last block.

## Plan
1. Red tests for cleaned/build_facts/cross-post/breaks/body_items; measure the open corpus (done before code).
2. Add the `divider` body kind and edit reasons; replace every repeated copy and divider band with a collapsed divider; drop cross-post furniture from a per-source count passed at pool time.
3. Score the author break first in `facts/breaks.py`; print a centred accent style block in `styles/magazine/blocks.json` and `flow/pieces.py`; render one corpus page and report.

## Progress
- 23 Nov 2026: measured corpus, implemented divider facts and breaks, corrected the lead-repeat rule, rendered a4/phone evidence pages; no commit.

## Recall
<!-- `harness recall --domain D --for TASK-DK0001` appends one `### ` line per domain.
     The gate (check --fail-on-seam) requires a line per touched seam domain. -->

## Artifacts
- `harness-local/agent-workflow/evidence/dividers/patch.diff` (vs `e8cf6de7`, 1438 lines).
- `evidence/dividers/corpus-before.json`, `corpus-clean-before.json`, `crosspost-before.json`, `corpus-after.json`, `cuts-after.json`.
- `evidence/dividers/divider-a4-p11.png`, `divider-phone-p21.png`.

## Claims
<!-- One row per claim. Every row needs a probe and a result. `not proved` is mandatory, even
     if it says "nothing beyond this row" - a claim without its negative is the defect this
     column exists to stop. `make audit-tasks` checks this file and every other.
     Legacy files still use the structured `- kind:` list below; both shapes are accepted. -->

| claim | probe | result | not proved |
|---|---|---|---|
| Repeated pictures and bands become content-free author breaks | `pytest -q tests/test_curated_dividers.py` | 14 passed | Nothing about the browser renderer |
| A hero repeated once keeps its lead; two body copies lose it | two tests in `test_curated_dividers.py` plus `corpus-after.json` | 26 unique items lose their lead, down from 177 raw lead repeats | No sealed corpus |
| Cross-post furniture is removed at pool time | `crosspost-before.json`, `corpus-after.json` | 15 pictures, 57 items before; 53 items carry `source_furniture` edits after | No check of other days |
| Breaks are stated on facts and prefer the author's mark | `cuts-after.json` | 19 items carry an author reason; 18 best cuts move | The flow's preview still uses paragraph count; scored cuts are facts, not yet the printed cut |
| Targeted regression set | 21-file pytest under memguard 3000 1200 | 402 passed, 7 xfailed | Not `make verify-fast`/`verify-full` |
| Light gate | ruff check/format, pyrefly, lint-imports, check_sizes | all pass | No OpenAPI/Docker/full frontend gate |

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
- **Current state:** ready for manager merge; no commit.
- **Next action:** merge first, then resolve Stories6 against the changed contract.
- **PR:**
- **Merge commit:**

## Verification

``` bash
make verify-fast
```
