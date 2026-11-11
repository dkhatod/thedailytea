---
id: TASK-DK0341
title: "a page may hold more than one item"
owner: "Dhruv Khatod"
branch: ""
base: "9f8b02c35a8139485a198d27ef0ab11baf2b7ecd"        # HEAD sha at task creation; the gate diffs base..HEAD
status: NOT_STARTED
subproject: "composition"        # foundation | ingestion | composition | layout | onboarding
depends_on: []        # e.g. ["TASK-041"]
created: "2026-11-11"
updated: "2026-11-11"
---

## Goal

**A page may hold more than one item.** Today it cannot, and that single invariant is why the paper reads as *"a copy-paste of
articles with better filters"*: fifteen pages, three items, **zero pages holding more than one thing**.

## Non-goals

<What this task deliberately does NOT touch.>

## Definition

**Reading.** `TASK-DK0330` named the hole and priced it, then stopped at the model:

> *"A page's `ranges` index **one item's body** (`Page.item`, and `contract.py` refuses a range against another item's body), so
> 'the next story's head + N lines on this page' is **a page of two items** — a model change in `contract.py`/`ledger.py`/`heads.py`,
> plus the surfaces."*

And the numbers that make it urgent, from \`9f8b02c3\` on \`long-read\` A4:

| page | used | free (column-px) | next opening priced | the page did not take it |
|---|---|---|---|---|
| 6 | 1064.3 of 1501.3 | **437.0** (218.5 of sheet) | **135.0** | yes |
| 13 | 1204.7 | **296.6** (148.3) | 135.0 | yes |

**Plus the monotony record**: \`review.monotone {shape: [2, 12], pages: [2…15]}\` — **thirteen consecutive two-column pages**.

**Assumptions.** (1) A page becomes a **list of placements**, each naming its own item and its own ranges — the model change the
task is about. (2) A story that starts on a page it shares still **opens** properly: its head, its deck, its byline and at least
N lines, or it does not start there. (3) Every invariant that reads "the page's item" becomes "the page's items": the ledger's
reading order, the heads' per-piece identity, the fold's re-join, the door's held accounting, the reader's adapter. (4) The page
still ends on an edge; a second item never pushes a page over its box — the refusal already exists.

**Rewritten ask.** A page carries one or more placements; a finished story's page takes the next story's opening when the room
holds its price; the plan states each placement's item, ranges and role, and every consumer that assumed one item per page is
changed with it. Nothing is re-derived to hide the model change.

**Owner and reviewer ruling (2026-11-11), which sharpens this task: breadth is earned on the showcase pages, never a quota.**
A page **may** hold more than one item; the edition **chooses** where. The edition moves in three movements — **showcase →
deeper → close**:

1. the **showcase** pages (the opening and the early pages) carry a lead, something else, and a reason to turn;
2. the **deep** pages may carry nothing but the article, and that is not a failure — the measure is comfortable, the
   continuation is unmistakable, headings and images appear where the material earns them, the page ends cleanly;
3. the **close** says what was held or is elsewhere, without pretending a link is an included article.

The failure this task removes is **a page that is the next chunk of text with no attention to hierarchy, continuity, or space** —
not a quiet page. So the falsifier is not "a third of pages hold two things"; it is **the showcase pages carry breadth and the
deep pages are intentional**, and the plan can say which page is which.

**Ambition.** Goal beyond the goal: **the paper stops being a reprint.** A page with a lead and the next story's opening is the
difference between a chapter and a page, and it is the single cheapest change to how the paper *feels*.

**Falsifiers.**

1. **Page 6 takes the opening**: its free 437.0 column-px carries the next story's head + ≥N lines (priced at 135.0), and the
   placement names both items.
2. **Page 13 either takes it or says why**: with 296.6 free and a 135.0 opening, taking it is preferred; refusing it must name
   the share rule that prevented it.
3. **Every consumer survives**: the ledger's reading order, the heads' identity check, the fold's re-join and the doors all pass on
   a page with two items — the sweep over all eight shapes, not one fixture.
4. **No page over its box**, `overflow_px == 0` everywhere, and the monotony count falls: \`long-read\` A4 must not have thirteen
   consecutive pages of the same shape, and the record says the new number.
5. **Mutation**: remove the second placement and falsifier 1 reddens; leave a consumer reading "the page's item" and its test
   reddens.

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

- **Consumer and outcome:** What must receive or use the result?
- **Plausible failure:** What could look correct here but fail at the boundary?
- **Falsifier:** What independent check would catch it, and what valid case must pass?

## Plan

1. Read `contract.Page`, `ranges`, the refusal in `check_contract`, and every reader of `page.item` — the graph is the job.
2. Model: a page holds placements; each names item, ranges, role.
3. Change the consumers one at a time, each with its test, in this order: contract → ledger → heads → fold → doors → reader adapter.
4. Prove the two pages, then the sweep, then the monotony number.
5. This is a slice, not a turn: report at the model boundary before changing consumers.

## Progress
- <date>: <what happened, what was decided>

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
