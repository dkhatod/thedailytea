---
id: TASK-DK0251
title: "A listing says out today, never a countdown"
owner: "Dhruv Khatod"
branch: ""
base: "39cff41269021bfb24f6b6570d23ecaa8d099ce5"        # HEAD sha at task creation; the gate diffs base..HEAD
status: ABANDONED
subproject: "composition"        # foundation | ingestion | composition | layout | onboarding
depends_on: []        # e.g. ["TASK-041"]
created: "2026-11-11"
updated: "2026-11-11"
---

## Goal

A listing prints what is **here**, not what is coming. Done means an episode, release or event whose date **is** the
 edition's date prints as *out today* / *on today*; a future date prints as a date; **no countdown appears anywhere**
 ("in 3 days", "2 days left"), and a listing with no date prints without one rather than inventing one.

## Non-goals

No change to how a listing is drawn beyond its wording and its date field; no new device. It does not decide whether a
 listing is a brief or a row (DK0250 and the archetypes do).

## Definition
<!-- Read .agents/skills/be-ambitious/SKILL.md before you fill this in: the seven
     fields below are its output plus the four rules in AGENTS.md "Before you
     start", not a form to guess at. Fill it before Plan and do not start work
     until every field is answered. A task without a Definition is a request, not
     a task. Routine work still gets one line per field, plus one sentence saying
     why it is routine. -->
- **Assumptions and readings:** The owner's ruling, verbatim in intent: *"maybe we showcase the anime which is coming out
 on the day of bc user can be like oh it came out rather than oh it's gonna come in 3 days… 2 days … etc."* A countdown is
 a notification, not a newspaper. Two readings: (a) suppress future dates entirely, (b) print the date plainly. I chose (b):
 a date is a fact, and a reader may be planning.
- **Questions asked:** none — the ruling is explicit. The one sub-question answered here: an *unknown* date prints as no
 date, not as "TBA" (a word we would be inventing).
- **Beyond the ask:** a professional would make the day's listings a **section with a header the edition earns**: "On today"
  when at least one listing is dated today, absent otherwise — so the reader learns what happened, and the paper never
  carries an empty column headed "coming up".
- **Raw material:** `intent/profile.py` (where the item's dates live), `composition/kinds.py`, the AniList plugin's payload
  (`air_date`, per ADR-0045), `looks.py`'s `agenda` look, `intent/archetypes.py` (a `catch-up` page), and the owner's ruling
  in `harness-local/agent-workflow/material-native-encounters.md`.
- **Method and tools:** compare the item's date to the edition's date in one place; the wording lives beside the look that
  prints it; a test for each of today / future / past / missing.
- **Independent proof:** four falsifiers: (1) today's episode says *out today*; (2) a future date prints its date and the
  string "in N days"/"N days left" appears nowhere in the plan or the page; (3) a past date prints plainly (a catch-up is
  legitimate); (4) a missing date prints with no date and no invented word. Plus: a day with no dated-today listing has no
  "On today" header.
- **Rewritten ask:** "Make a listing say what is here: out today when it is, its date when it is not, nothing when we do
  not know — and no countdowns anywhere in the paper."

## Budget
- max_attempts: 3
- max_duration: 4h
- max_tool_calls: 50

## Exception policy
- on_verification_failure: retry_once_then_block
- on_seam_warning: recall_rules_then_continue
- on_budget_exhausted: block_with_incomplete_list

## Plan
1. Find where an item's date reaches the plan and the page today; write down the three places that word would appear.
2. One comparison (item date vs edition date) and one wording table beside the look.
3. Four tests as above, plus the header rule.
4. Composition suite; report any fixture that was printing a countdown.


## Progress
- 2026-11-11: opened from the owner's ruling. A countdown is a notification, not a newspaper.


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
Abandoned 2026-11-15: expired composition direction; any code it left goes at plan step 9 (owner approved archiving; manager call on the reviewed-but-unmerged files).
