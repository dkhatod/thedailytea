---
id: TASK-DK0224
title: "Profile the material before any page is decided"
owner: "Dhruv Khatod"
branch: ""
base: "3814b43858d8527bbbaaa97e1c552ca767ca6f00"        # HEAD sha at task creation; the gate diffs base..HEAD
status: ABANDONED
subproject: "composition"        # foundation | ingestion | composition | layout | onboarding
depends_on: []        # e.g. ["TASK-041"]
created: "2026-11-11"
updated: "2026-11-11"
---

## Goal

Build `MaterialProfile`: for every item the day offers, the facts a stance decision and a banker choice
actually read — block count and word count, pictures with their real aspects, caption present or not, deck
present or not, the item's kind and shape (single subject, digest, directory), **one quotable sentence** when
the item has one, and **the figures the item itself states**. Done means: a real edition profiles with zero
invented facts, every figure carries the clause it came from, an item with no text and no picture is refused
with a `{kind, code, params}` reason, and a test proves a number the item does not state can never appear.

Rung 1 of the overhaul (`harness-local/agent-workflow/composition-overhaul.md`, M1). It runs after the
pending PR merges; the branch is `feat/section-matching-tags` until then.

## Non-goals

No page, no archetype, no stance choice, no banker, no reader change, no setting, no change to the legacy
composer. This module decides nothing about layout — it only says what the material is. It does not add an
LLM call: a quotable sentence is selected, never generated.

## Definition
<!-- Read .agents/skills/be-ambitious/SKILL.md before you fill this in: the seven
     fields below are its output plus the four rules in AGENTS.md "Before you
     start", not a form to guess at. Fill it before Plan and do not start work
     until every field is answered. A task without a Definition is a request, not
     a task. Routine work still gets one line per field, plus one sentence saying
     why it is routine. -->
- **Assumptions and readings:** Two readings existed: (a) the profile is a scoring input for ranking, (b)
the profile is the raw material a design decision reads. I chose (b) because the overhaul's whole claim is
that a page is a *sentence in a grammar*, and a grammar needs facts about the material before it can choose
a move. I assume "quotable" and "stated figure" are **selection** problems (a candidate must already exist in
the text), not generation problems, because ADR-0071 §7 forbids an invented quote, statistic or deck.
- **Questions asked:** The owner answered four at alignment: overhaul after the PR; Broadside first; curation
is blocks + stance + pin; the reader is sheets + read in place (`harness-local/answers.md`, Q72 context in
`composition-overhaul.md`). No further question was needed: the refusals are already decided by ADR-0071 §7.
- **Beyond the ask:** A professional would make the profile **auditable**, not merely available: every figure
keeps the clause and the block index it came from, and every quotation keeps its offsets, so the critic can
print "page 3 says 412 states; block 18 of the story says 412" and a reader can check it in one click. That
turns "never invented" from a promise into a query.
- **Raw material:** `docs/paper-stance-build.md` §1 (the profile's fields and its refusal), `docs/paper-north-star.md`
(beats 1, 3 and 4: what a chart/page needs), ADR-0071 §5 (statistics "numbers the story or the edition
already has, lifted") and §7 (nothing invented), `backend/app/composition/segments.py` (the existing block
split), `backend/app/composition/kinds.py` (item kinds and their shapes), the frozen ten-story corpus, and
two real items from a live source: one with a caption and a deck, one without.
- **Method and tools:** read the real item versions, not a fixture; extract candidates with a deterministic
rule (sentence length and shape for quotation, a numeral with its clause for a figure); store offsets, not
strings alone; type the output and refuse at the seam. Compare against what a human would pick on 20 items
and record the disagreements — that is the calibration, not accuracy.
- **Independent proof:** three falsifiers, all outside this module: (1) a test that every `figure` substring
occurs in the item's own text at the recorded offset; (2) a test that every `quotation` is a contiguous
slice of the item's text (so a paraphrase cannot pass); (3) the critic's `statless` term — a page that prints
a number the profile did not carry cannot happen, and a page that carries a figure the item does not state
fails to build. A human read of 20 profiles is the fourth check and is recorded, not averaged.
- **Rewritten ask:** "Build the profile every design decision in this overhaul reads: today's items measured
into typed facts — counts, aspects, captions, decks, shape, one verbatim quotable sentence and the figures
each item states — with the source of every quotation and figure recorded so a test can prove nothing was
invented, and a named refusal for material that cannot enter a page."

## Budget
- max_attempts: 3
- max_duration: 4h
- max_tool_calls: 50

## Exception policy
- on_verification_failure: retry_once_then_block
- on_seam_warning: recall_rules_then_continue
- on_budget_exhausted: block_with_incomplete_list

## Plan
1. Read `segments.py`, `kinds.py` and two live items; write the field list as a table with the source of each
   field and what decision consumes it. No field without a consumer.
2. `backend/app/composition/intent/profile.py`: typed `MaterialProfile`, one item at a time, deterministic.
   Refusals first (no text and no picture; a picture whose aspect cannot be read), then facts, then candidates.
3. Quotation and figure extraction with offsets and the clause; a refusal when the best candidate is below the
   bar rather than a worse one chosen silently.
4. Tests: every quotation is a contiguous slice; every figure occurs at its offset; a paraphrased sentence and
   a derived percentage both fail; an item with no text and no picture refuses with its reason.
5. Calibrate on 20 real items against a human pick; record disagreements in the task, not in a score.

## Progress
- 2026-11-11: task written at plan time. Work starts after the pending PR merges, on a branch off `main`.

## Progress
- <date>: <what happened, what was decided>

## Recall
### 2026-11-11T04:08:59+00:00 composition: RULE-006, INBOX, INBOX, INBOX, INBOX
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
- **Current state:** CODE_COMPLETE on `feat/composition-overhaul`. `c464617` + the Q83/Q87 rounds
  (`f9087a0`, `d0c29aa`) + `46ce41d`. Three review rounds: deck preference, picture policy, zero dimensions,
  identity, quote-vs-claim, cover metadata — all fixed with the reviewer's reproductions as red-before.
- **Next action:** none. The profile is read by the sequence; the drawing path (M4) turns "may print" into
  "prints".

- **Next action:**
- **PR:**
- **Merge commit:**

## Verification

``` bash
make verify-fast
```

## Abandoned
Abandoned 2026-11-15: expired composition direction (docs/README.md).
