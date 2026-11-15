---
id: TASK-DK0235
title: "Let a day of media and no body earn a front page"
owner: "Dhruv Khatod"
branch: ""
base: "e4c30dcc53f28ff0fea05798a9723d3ac24ea507"        # HEAD sha at task creation; the gate diffs base..HEAD
status: ABANDONED
subproject: "composition"        # foundation | ingestion | composition | layout | onboarding
depends_on: []        # e.g. ["TASK-041"]
created: "2026-11-11"
updated: "2026-11-11"
---

## Goal

A day of music, podcasts or videos — art and metadata, no body text — cannot compose a front page today:
`front` requires the lead to carry `MIN_PAGE_BLOCKS` body blocks, so a media-only day earns nothing and the edition
either fails or opens on a `department`. Done means such a day composes a front: an archetype whose material requirement
is **art and titles** rather than blocks, earning the stance's rack-shaped page, with its own refusal that names what it
lacked (`art`, `titles`, `enough items`).

## Non-goals

No change to the reading/briefs pages, no new device beyond what the stance already names (`cover_rack`),
no reader redesign. It does not decide how a rack looks beyond the stance's existing shape tokens.

## Definition
<!-- Read .agents/skills/be-ambitious/SKILL.md before you fill this in: the seven
     fields below are its output plus the four rules in AGENTS.md "Before you
     start", not a form to guess at. Fill it before Plan and do not start work
     until every field is answered. A task without a Definition is a request, not
     a task. Routine work still gets one line per field, plus one sentence saying
     why it is routine. -->
- **Assumptions and readings:** Two readings: (a) a media-only day is a `department` and needs no front, (b) it
  needs a front or the paper opens on a shelf with no invitation. The north star's beat 1 ("invitation: this was made for
  me today") decides it: an edition that opens on a department has no invitation, which is a design failure, not a
  material one. So (b).
- **Questions asked:** none needed on the goal; the owner has asked for the sweep to include this case. The open design
  question — how many items make a rack a front — is recorded in the Plan as a bar to be challenged, not guessed
  silently.
- **Beyond the ask:** a professional would make the **front's requirement relative to the day**: `front` requires either
  a lead's blocks *or* a rack's items, and the reason says which one earned it. That keeps one archetype instead of two
  competing ones, and it makes the refusal honest on a day with three tracks and one story.
- **Raw material:** `intent/archetypes.py` (the role table, `revisit demand`, `revalidate`), `intent/pages.py` (search
  and scoring), `intent/furniture.py` (the reserve), the stance's `ARCHETYPES`/devices (`cover_rack`, `placard_index`),
  `docs/paper-pages.md` (the archetype's furniture), ADR-0071 §2, and the profile's `printable_pictures`/`shape`.
- **Method and tools:** add the rack requirement to `front`'s earn rule; give the reserve a rack height; write the day
  from real AniList/YouTube items already in the fixtures (art-only, no body); prove it through the boundary
  (`page_material` → `revalidate`) rather than through a hand-built page.
- **Independent proof:** three falsifiers: (1) a day of six tracks with art composes a front whose material is the rack,
  and the page's reason says `cover_rack`; (2) a day with one story and three tracks earns the story-front, not the rack,
  and says so; (3) a day with art but no titles refuses the front by name (`titles`), rather than printing empty frames.
- **Rewritten ask:** "Let a media-only day open: `front` earns either a lead's blocks or a rack of art and titles, the
  reserve follows the shape it earned, and the reason says which — with a mixed day preferring the story."

## Budget
- max_attempts: 3
- max_duration: 4h
- max_tool_calls: 50

## Exception policy
- on_verification_failure: retry_once_then_block
- on_seam_warning: recall_rules_then_continue
- on_budget_exhausted: block_with_incomplete_list

## Plan
1. Read the front's current earn rule and reserve; write the rack's bar (items, art, titles) in this task with the
   number to be challenged.
2. Add the rack branch to `front`'s earn rule and its refusal; the reason names the branch (`lead` or `rack`) and the
   shape (`cover_rack`).
3. Give the reserve a rack height in `furniture.py`; the paginator must be able to hold it (a test that a rack page
   holds its items and no rows of body).
4. Three tests as above, built from art-only fixtures on the real kinds (`track`, `video`).
5. Composition suite; then a captured page once the drawing path exists (M4) — record that as not proved here.


## Progress
- 2026-11-11: opened from the guardrail sweep. A media-only day currently earns no front,
  so a Spotify or podcast day cannot open. `front` needs an alternative requirement, not a second role.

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

- **Corrected by the owner (Q99):** no cap on shelves and no adjacency rule. A limit is legitimate only when it is
  capacity, an explicit setting, or a refusal with a reason; "two shelves" was none of the three. A sparse day
  prints every shelf it has, and consolidation happens only when capacity forces it, recorded as `page.condensed`.

## Abandoned
Abandoned 2026-11-15: expired composition direction (docs/README.md).
