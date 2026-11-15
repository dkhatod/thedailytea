---
id: TASK-DK0340
title: "the edition is an attention curve: the index page, the close that completes, and a serendipity slot"
owner: "Dhruv Khatod"
branch: ""
base: "cda4b40c091f6d83b42766e4dec4e160cc3a82a9"        # HEAD sha at task creation; the gate diffs base..HEAD
status: ABANDONED
subproject: "composition"        # foundation | ingestion | composition | layout | onboarding
depends_on: []        # e.g. ["TASK-041"]
created: "2026-11-11"
updated: "2026-11-11"
---

## Goal

The edition is a **reading journey, not a pile of pages**: it has a rhythm, a page that orients, and a close that tells the reader
they are done. Today it has none of the three.

## Non-goals

<What this task deliberately does NOT touch.>

## Definition

**Reading.** `docs/studies/editorial-experience-evidence.md` (the owner's research, read against our paper). Three findings are ours
to act on, and the first is the honest diagnosis of *"a copy-paste of articles with better filters"*:

1. **Pacing is a sequence objective, not a page property.** No single page knows its neighbours, and our composer fills each page
   greedily and measures fill — it never asks whether three pages in a row are the same density. Measured today: `long-read` A4
   is **15 pages, 3 items, and 0 pages hold more than one item**; every reading page is the same shape, two columns of one story.
   Contrast is only meaningful when quieter material exists around it.
2. **The navigation layer is missing.** The seven-question page: brand ✓, importance ✓, story identity ✓, entry ✓, **navigation
   ✗**, depth ✓, **closure ✗**. The briefs page exists only when something is held, so in the ordinary case a reader cannot see
   what is inside the edition.
3. **Completion is a feature.** The research's sharpest line: *"I got something worthwhile, and I can stop now."* Our close page
   prints counts; it does not tell a reader the edition is finished, and it does not offer one way back.

**Assumptions.** (1) A rhythm check is a **review** signal, not a gate: three dense pages in a row may be right for a day. It
names the pages; a human decides. (2) The index states **what leads, what is inside, what was held** in less than a page — the
same three facts the close already knows. (3) The close's completion is a sentence and one door, not a new page. (4) A
**serendipity slot** is one item chosen because it is worth the reader's time, recorded with the reason — the pin's quiet sibling,
never a recommendation engine. (5) Nothing here invents material: every line comes from the source or the edition's own record.

**Rewritten ask.** The plan states an **attention curve** (each page's density and shape, with a recorded intent), a **monotony
check** that names three-in-a-row pages as a review line, an **index page** in the ordinary case, a **close that completes**, and
one **serendipity** slot with its structured reason.

**Ambition.** Goal beyond the goal: a reader can put the paper down feeling they finished something, and pick it up tomorrow
because of how it ended — the strongest thing print does that a feed cannot.

**Falsifiers.**

1. **The curve is stated**: every page carries a density/shape record and an intent (loud · quiet · rest · close), and the plan
   can name the loudest and quietest page of an edition.
2. **The monotony check names pages, not a verdict**: a fixture of three consecutive pages of the same shape reports those three
   page numbers; a fixture that alternates reports none. It never fails a build.
3. **The index exists in the ordinary case**: an edition with nothing held still has a page stating what leads, what is inside
   and what was held, in under a page, on A4 and phone, with no page over its box.
4. **The close completes**: it names what the edition did, what it held, and offers exactly one way back (the archive or
   tomorrow), and a reader can tell the edition ended.
5. **One serendipity slot**, with its reason recorded; an edition with no candidate records none rather than inventing one.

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

1. Read `docs/studies/editorial-experience-evidence.md`, then `plan.py`'s page assembly and the close page's rows.
2. The curve and the monotony check first (cheap, and it is the diagnosis).
3. Then the index page — reuse the **close page's** `counts` / `held` / `list` machinery (the briefs page
   exists only when something is held, which is the case the index is for), so the two pages share one
   vocabulary; it must exist when nothing is held.
4. Then the close's completion sentence; then the serendipity slot with its reason.
5. The five falsifiers, both shapes, no page over its box.

## Recorded rulings

**The index is numbered, and its listings resolve against the finished artifact** (owner, before the file
was free). A folio is a promise to a reader holding a printed paper: an unnumbered index is the cheap way
out, and a reader told "page 7" must be able to turn to it. The loop that makes this the only honest answer:
an index that takes a page number moves every number after it, including the numbers its own rows state. So
the rule, stated so it can be falsified:

- the index occupies a real folio, in its place in the sequence;
- its rows are resolved **after** the plan is built, so every number it states equals that page's own
  number in the same artifact — the `relocated` shape the codebase already uses for continuations; reuse
  it, never a second numbering;
- inserting or removing any page moves both together: delete a reading page and the index's numbers shift
  by one, with no row naming a page that does not exist;
- the index may list itself, on its own folio, without special-casing.

Caution from the same night's ledger: a sheet is a sheet in every count. If the index is one, its
`movement` is `showcase` and its rows are content, not regions, so `plan.page-count` and the drawn sheet
count must **both** move by one — the check the close page's adapter just passed.

## Progress
- 2026-11-11: framed; **held** for `plan.py` (the placement agent's share rule is in it). Owner ruled the
  index's numbering and the machinery to reuse. Nothing implemented, no file touched.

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

## Abandoned
Abandoned 2026-11-15: expired composition direction (docs/README.md).
