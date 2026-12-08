---
id: TASK-DK0286
title: "A trailer continues on the page with room"
owner: "Dhruv Khatod"
branch: ""
base: "ebd97c84bdfd8ad89cc17844ba3cdfcbbbebd821"        # HEAD sha at task creation; the gate diffs base..HEAD
status: ABANDONED
subproject: "composition"        # foundation | ingestion | composition | layout | onboarding
depends_on: []        # e.g. ["TASK-041"]
created: "2026-11-11"
updated: "2026-11-11"
---

## Goal

A trailer — the preserved tail of a closing run — continues on the page that has room, instead of opening a page of its
own with 663px of air under it.

## Non-goals

- Whether the trailer prints at all (it does; DK0270's per-block rule decides each block).
- Which head it prints under (DK0285 settled the identity: the piece it opens).
- The banker, the front reserve, the close page.

## Definition

**Reading.** After `DK0285` refilled the pages the cut had split, the measured `long-read` A4 plan is **10 pages** and
seven of them are 87–100% full. One is not: **p9, 218.0px of 881, 663px free**, holding blocks `46–49` — the preserved
trailer — under the head `On having zero motion`. `DK0281` ranked this cause second at 927.3px before the refill; what
remains is the trailer's own page.

The mechanism is the same one `DK0285` named for a picture: **a trailer is not a piece of its own.** The closing run gets
its own story key, so pagination ends the page and opens a new one for it.

**Assumptions.** (1) The trailer's blocks are already decided per block (DK0270), so this is placement only. (2) A page
may hold the end of one piece and a trailer while the head stays truthful — the trailer prints under the piece it belongs
to, and the head already says so. (3) A page that is full before the trailer still pushes it (no overflow).

**Ambition.** Goal beyond the goal: no structural accident of classification can create a page — the same invariant
`DK0285` gave us: no transformation increases the page count without adding material.

**Rewritten ask.** Let the trailer fill the page that has room, under the head it already has; if the room does not
suffice, it continues on the next page as normal text. Assert that `long-read` A4's trailer page disappears and no page
loses material.

**Decision on the breadth (owner-of-the-work: manager, 2026-11-11): the rule is not narrowed to `long-read`.**
The mechanism joins a closing run to the page with room. It also moves `image-heavy` A4 (8 → 7) and four tests that
encode the old structure, including another owner's accounting shape. Narrowing it by comparing the segment's title to
the platform label was rejected: that is a label deciding a behaviour (class 12), and after DK0270 P1b a *preserved* run
also carries the item's title, so the test would not exclude `image-heavy` anyway — its closing run prints blocks 32–33 as
`unresolved`, the same class of material as `long-read`'s.

Conditions on landing: the four tests are updated **deliberately**, each with its own reason in the commit message (a
claim keeps its assertion and changes only its shape); the fold edge gets its own falsifier (a joined trailer page that
folds renumbers folios, cues and the edition count correctly); no page may have empty ranges except the close page, so a
furniture-only run neither creates nor joins a page; and `image-heavy` A4's −1 is reported as sanctioned by the invariant,
with the blocks that moved.

**Falsifiers.**

1. `long-read` A4: the 218px trailer page is gone and blocks 46–49 print on the page that had room, with the head the
   identity rule requires.
2. Total page count falls by one for that material, and no other page's membership changes.
3. A synthetic case where the page is full: the trailer moves to the next page and is not dropped or clipped.
4. No page prints a trailer under a head that does not own it (the identity falsifier from `DK0270` P1b still holds).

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

1. Reproduce: p9's 218px with 663px free, and the story key that ends the page.
2. Let the trailer continue on the page with room, under the existing identity.
3. Assert the four falsifiers on the measured plan; rebuild once.

## Progress
- <date>: <what happened, what was decided>

## Recall
<!-- `harness recall --domain D --for TASK-DK0001` appends one `### ` line per domain.
     The gate (check --fail-on-seam) requires a line per touched seam domain. -->

## Artifacts
- <PR URL, migration files, ADR links>
- **Bodies that do not produce a fold, and the mechanism that caught them.** The three constructions
  tried while looking for an integration body that folds after this change; the next person will try
  the same three, so they are recorded with what stopped each one.
  1. *Keep the closing run, add a short third item.* The third item is never paginated: one item is
     the edition, the rest are **held** (`close.spent`, held: 2). Caught by: no page for the item.
  2. *A heading and a one-line tail, 12–16 paragraphs, then 18–19.* Page 2 absorbs the tail at 12–16;
     at 18–19 the tail page appears with share 0.085 / 0.169 but **does not fit** the page before it,
     so it is `page.thin.accidental`, not a fold. Caught by: the thin page's own fit test.
  3. *A wide `1503×65` strip plus the closing run, 10–13 paragraphs.* The strip prints at 28.4px
     (`picture.short-at-full-width`) and the run lands in **`segment.held`** (share 0.102–0.153) — the
     hold path, not a fold. Caught by: `segment.held`, which `TASK-DK0287` then made honest.
  Conclusion: the fold's renumbering claims are proved on hand-built pages through
  `folding.earn_pages`; an integration body that folds is not to be invented.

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

## Abandoned
Abandoned 2026-11-15: expired composition direction (docs/README.md).
