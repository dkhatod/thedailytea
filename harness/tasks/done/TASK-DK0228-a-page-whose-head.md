---
id: TASK-DK0228
title: "A page whose head it prints can still be bound"
owner: "Dhruv Khatod"
branch: ""
base: "f34e6ae15ca1632c8d048b1af2b0b301619873ef"        # HEAD sha at task creation; the gate diffs base..HEAD
status: ABANDONED
subproject: "composition"        # foundation | ingestion | composition | layout | onboarding
depends_on: ["TASK-DK0227"]        # e.g. ["TASK-041"]
created: "2026-11-11"
updated: "2026-11-11"
---

## Goal

Two of the 75 drawn pages in today's snapshots refuse to bind their head, because a continuation page can
print a **display title** and `folding.head_digests` only accepts a head where the page opens the piece. The
refusal is correct about the evidence it has and wrong about the page: those pages do print a head, and the
fold over them can never verify. Done means: the head a page prints is derived from the same author the page
uses — the plan's per-page title, which needs `plan.py`'s `starts_piece` rather than a guess from
`contract.py` — a continuation page with a display title binds and verifies when measured, and a fold over it
stops reporting `unverified: head` for a page that prints one.

## Non-goals

No new device, no stance work, no reader change, no change to the shape store or the gate. It does not
touch `folding.py`'s merged-sheet furniture rule (proved at `2ebad57`) or the material hash (Q64/Q69).
Correcting the already-shipped continuation-page behaviour is not in scope: if a continuation page should not
print a display title at all, that is a different task and it needs its own reason.

## Definition
<!-- Read .agents/skills/be-ambitious/SKILL.md before you fill this in: the seven
     fields below are its output plus the four rules in AGENTS.md "Before you
     start", not a form to guess at. Fill it before Plan and do not start work
     until every field is answered. A task without a Definition is a request, not
     a task. Routine work still gets one line per field, plus one sentence saying
     why it is routine. -->
- **Assumptions and readings:** I read the finding as "the binding refuses a page that legitimately prints a
  head", not "the page is wrong". Two readings: (a) make the page stop printing a title, (b) teach the binding
  where the title comes from. I chose (b) because the drawn page is the witness: a rule that changes what
  prints is a composition change, and this task is about a claim that cannot be made, not about a page that
  should not exist.
- **Questions asked:** none needed — the agent's finding names the missing input (`plan.py`'s `starts_piece`)
  and the two affected pages. The owner's standing decision (`answers.md` Q68) is that an input that cannot be
  stated is `unverified` with the field named; this task narrows *which* pages genuinely cannot state it.
- **Beyond the ask:** A professional would make the rule **one author** rather than two: today `contract.py`
  and `plan.py` each decide something about a page's head. The durable fix is a single `head_of(page)` used by
  the plan's writer and the folder's reader, so "the title a page prints" has one derivation — the same move
  that fixed the material hash.
- **Raw material:** `backend/app/composition/intent/folding.py` (`head_digests`, `PageIdentity.head`,
  `_unverified(..., head_moved=True)`), `backend/app/composition/intent/plan.py` (`starts_piece`, the lead
  region and the per-page title), `backend/app/composition/intent/contract.py` (`stated_pages(head=…)`),
  `scripts/slice/build.py` (`plan_refusal`, `DrawnPage.head`), and the two refusing pages:
  `long-read` phone page 10, `image-heavy` phone page 15.
- **Method and tools:** read the two refusing pages' plans and DOM snapshots first and write down which text
  each prints; then derive the head from the plan's own statement for that page; then re-probe those two pages
  and assert they verify, with the same falsifier style as `f2e1d81e`'s tests (drop the derivation, the test
  must fail).
- **Independent proof:** (1) the two named pages move from `unverified: head` to `verified: true` in a
  measured record — not a read-only diagnostic; (2) a mutation that reverts to the old `head_digests` rule
  fails exactly those two tests; (3) a page that prints **no** head still refuses with `head` named, so the
  fix cannot pass by accepting everything.
- **Rewritten ask:** "Make the head a page prints derivable by one rule: use the plan's own per-page title
  (which knows `starts_piece`), prove the two refusing pages bind and verify when measured, and keep the
  refusal for a page that genuinely prints no head."

## Budget
- max_attempts: 3
- max_duration: 4h
- max_tool_calls: 50

## Exception policy
- on_verification_failure: retry_once_then_block
- on_seam_warning: recall_rules_then_continue
- on_budget_exhausted: block_with_incomplete_list

## Plan
1. Read the two refusing pages' plans and snapshots; record the text each prints, and which of the three
   (title/deck/byline) `head_digests` currently wants.
2. Derive the head from the plan's per-page title and `starts_piece`; keep one derivation used by both the
   plan's writer and the folder's reader.
3. Tests: the two pages verify when measured; a page with no head still refuses with the field named; a
   mutation that restores the strict rule fails exactly those tests.
4. Run the measured loop for those pages (build → re-probe → `--measured`) and record the result in this task.


## Progress
- 2026-11-11: opened from the fold agent's report (finding (a)); waiting on the Broadside proof so the measured loop runs once, on a settled engine.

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
