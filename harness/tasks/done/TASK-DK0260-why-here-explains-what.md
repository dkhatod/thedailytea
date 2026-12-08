---
id: TASK-DK0260
title: "Why here? explains what the page refused, not only what it printed"
owner: "Dhruv Khatod"
branch: ""
base: "92348f3e9f887b93e6bd916fbc29506065bc4caf"        # HEAD sha at task creation; the gate diffs base..HEAD
status: ABANDONED
subproject: "frontend"        # foundation | ingestion | composition | layout | onboarding
depends_on: []        # e.g. ["TASK-041"]
created: "2026-11-11"
updated: "2026-11-11"
---

## Goal

The reader's "Why here?" panel explains **what the page refused**, not only what it printed. Today a placement
 frozen with `look_refused` (`{"look", "missing", "has"}`) prints *"Printed as line rather than story"* — true, and silent
 about the missing body. Done means the panel reads `look_refused` and says the reason in the reader's words: *"printed as
 an index line: the story has no body text"*, and a test renders that sentence from a placement that carries the facts.

## Non-goals

No change to the composer's rule, the placement's fields, or the settings answer. It does not add a new
 reason code: `look.unmet` exists and is registered; this displays what is already frozen.

## Definition
<!-- Read .agents/skills/be-ambitious/SKILL.md before you fill this in: the seven
     fields below are its output plus the four rules in AGENTS.md "Before you
     start", not a form to guess at. Fill it before Plan and do not start work
     until every field is answered. A task without a Definition is a request, not
     a task. Routine work still gets one line per field, plus one sentence saying
     why it is routine. -->
- **Assumptions and readings:** Stored evidence and displayed evidence are two different claims, and the reviewer is
  right that only the first is proved today. The placement freezes `look_refused` with `missing`/`has`; the formatter reads
  the look and the adjustment, not the refusal.
- **Questions asked:** none needed — the reviewer named the gap and the fields exist.
- **Beyond the ask:** a professional would make the panel's sentence **derived from the frozen fields** rather than
  re-deciding: `missing: ["body"]` becomes "no body text", `missing: ["art"]` becomes "no picture", and an unknown field
  prints as itself rather than a euphemism — so a new field name cannot produce a sentence nobody wrote.
- **Raw material:** the placement's `presented_as` record (`walk_state.presented`), `ReaderArticle`/`ArticleReader`
  (*Why here?*), `frontend/src/lib/paper/layout.ts` (the answer's types), and the frozen `look_refused` shape in
  `backend/app/composition/looks.py`.
- **Independent proof:** a render test on a placement with `look_refused: {look: story, missing: [body]}` asserting the
  sentence contains the reason; a second with `missing: [art]`; and one where nothing was refused, asserting the old
  sentence is unchanged. Plus: the panel never claims a reason the record does not carry.
- **Rewritten ask:** "Make the reader's Why here? panel say what the page refused and why, derived from the frozen
  `look_refused` fields, with a render test per missing field."

## Budget
- max_attempts: 3
- max_duration: 4h
- max_tool_calls: 50

## Exception policy
- on_verification_failure: retry_once_then_block
- on_seam_warning: recall_rules_then_continue
- on_budget_exhausted: block_with_incomplete_list

## Plan
1. Read the placement's frozen `look_refused` and the current sentence.
2. Derive the words from `missing`/`has`; keep the old sentence when nothing was refused.
3. Three render tests as above.
4. `npm run check` and the reader render suite.
## Progress
- 2026-11-11: opened from the reviewer's caveat: the composer stores the refusal, the panel does not read it.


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
