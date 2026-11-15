---
id: TASK-DK0250
title: "The profile says what an item is for, and why"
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

The profile answers a second question with a reason: **what is this item for?** Done means every item carries
 `suitability` — `authored` · `listing` · `media` · `pointer` · `promotional` — with the signal that decided it
 (`paragraphs`, `air-date`, `art-and-destination`, `title-and-link`, `call-to-action`), the looks and archetypes read
 capability **first** and suitability **second**, and a video's description can never be printed as a story however long it
 is.

## Non-goals

No new source, no registry keyed by source, no per-preference setting. It does not decide pages (the sequence does) or
 drawing (M4). It does not attempt to detect advertising intent beyond the signals the text itself carries.

## Definition
<!-- Read .agents/skills/be-ambitious/SKILL.md before you fill this in: the seven
     fields below are its output plus the four rules in AGENTS.md "Before you
     start", not a form to guess at. Fill it before Plan and do not start work
     until every field is answered. A task without a Definition is a request, not
     a task. Routine work still gets one line per field, plus one sentence saying
     why it is routine. -->
- **Assumptions and readings:** The owner agreed with the whole table and with the two named examples (a video
  description is ad copy; an episode is a listing). The gap is that **capability answers "can", not "should"**: a YouTube
  description has a body and is eligible for `story` under `d251203`, and that is the defect this task closes one layer up.
- **Questions asked:** the owner answered the design questions directly. Their rulings: a video description is never
  printed; an episode may be a condensed brief; pointers are one index line; promotional copy is excluded **with its reason
  recorded**; a media entry is never skipped for lacking art. This task carries the middle field those rules need.
- **Beyond the ask:** a professional would make the class **arguable**, not just computed: each item records the signal
  that decided it and the runner-up (`suitability: {class, signal, competing}`), so a wrong call is a conversation about one
  signal rather than about the whole engine. Cheap, and it is what makes an automated judgement reviewable.
- **Raw material:** `composition/capability.py` (`fields_of`, `_body_text`, `_is_text_block`), `intent/profile.py` (where
  the item's facts are gathered), the item envelope's payload keys per kind (`docs/plugins.md`), real examples in the tree
  ("The states come for OpenAI" authored; "The Apothecary Diaries Season 3" listing; a YouTube description promotional;
  "Open Thread 456" pointer), `docs/adr/0068` (sponsor chrome) and the owner's ruling in
  `harness-local/agent-workflow/material-native-encounters.md`.
- **Method and tools:** derive the class from signals already in the profile; a rule table, one author; the class is
  **additive** to capability, never replacing it: a class cannot make an ineligible look eligible.
- **Independent proof:** four falsifiers: (1) a long YouTube description profiles as `promotional` and prints no body text
  even though `body` is present; (2) an AniList episode profiles as `listing` with `air-date` as the signal; (3) a real
  article profiles as `authored`; (4) a title-and-link item profiles as `pointer`, and a consumer that tries to print a
  teaser for it is refused. Plus one test that the class **cannot** widen capability: a `listing` with no body is still
  refused `story`.
- **Rewritten ask:** "Give the profile a second answer with a reason: what is this item for, judged from signals in the
  text, additive to capability and never a substitute for it — so a description that is an advertisement can never print
  as a story."

## Budget
- max_attempts: 3
- max_duration: 4h
- max_tool_calls: 50

## Exception policy
- on_verification_failure: retry_once_then_block
- on_seam_warning: recall_rules_then_continue
- on_budget_exhausted: block_with_incomplete_list


**Promoted by ADR-0071 amendment 01 §5 — capability is not suitability.** ADR-0078 decides whether a look *may* carry an item
(the item has the fields the look needs). That is capability, and it is a gate. **Suitability is a ranking**, and it is a
different module: a video description may contain enough text to fill a column and still be a poor article; a usable image is
not necessarily a worthy lead. A song, an event, a video, a short link and a long investigation must not have to impersonate a
newspaper article to earn space. Falsifier: an item that passes capability and should not lead (a 1,400-word video description)
is ranked below a 600-word investigation of the same relevance, and the plan records why.

## Plan
1. Write the signal→class table in this task, with the examples from the tree named beside each row.
2. Add `suitability {class, signal, competing}` to `MaterialProfile`, derived from the payload the item already carries.
3. Read it after capability in whichever consumer forbids a class: the story/brief path refuses `promotional`, and a
   `pointer` may only become a `line`.
4. Tests: the four falsifiers plus the additive test.
5. Record the classification of the four real examples and diff it against the owner's rulings.


## Progress
- 2026-11-11: opened from the owner's rulings after the material-native discussion. Capability is the floor;
  suitability is the missing middle.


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
