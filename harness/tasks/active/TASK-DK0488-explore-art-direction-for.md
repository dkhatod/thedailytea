---
id: TASK-DK0488
title: "Explore art direction for today's plugins before FormRoute"
owner: "Dhruv Khatod"
branch: ""
base: "8261d4f0e0f18e814974b7972ad5d256f9605073"        # HEAD sha at task creation; the gate diffs base..HEAD
status: IN_PROGRESS
subproject: ""        # foundation | ingestion | composition | layout | onboarding
depends_on: []        # e.g. ["TASK-041"]
created: "2026-11-28"
updated: "2026-11-28"
---

## Goal

<One or two sentences. What does "done" mean? Be precise enough that the
final claim can be verified against it.>

## Non-goals

<What this task deliberately does NOT touch.>

## Definition
<!-- Read .agents/skills/be-ambitious/SKILL.md before you fill this in: the seven
     fields below are its output plus the four rules in AGENTS.md "Before you
     start", not a form to guess at. Fill it before Plan and do not start work
     until every field is answered. A task without a Definition is a request, not
     a task. Routine work still gets one line per field, plus one sentence saying
     why it is routine. -->
- **Assumptions and readings:** These are static art studies, one per archetype, for today's plugins (rss, substack, anilist, youtube, all_events). They are untracked renders under harness-local/review/shots/, with evidence under harness-local/agent-workflow/evidence/<lane>/, and they change no product code. They exist to derive the FormRoute interface and house rules from real work rather than speculation. web_recipe is a generic scraper and gets no study.
- **Questions asked:** The owner asked for these explorations before FormRoute, so that design does not tunnel-vision on one type. The owner then narrowed the scope to today's plugins only. Owner feedback sets the rules: hierarchy by scale, never by omission; mindful ambition; colour composed, not collected; title first, with numbers as metadata; ink-light print as a future house style.
- **Beyond the ask:** Turn each study's taste into house rules a machine can apply (a colour script as a function, a type-scale order, a form-size rule), plus a FormRoute engine feed (form ids, slots, generic primitives with real caller counts). Then run a whole-issue study on one real day that judges the rhythm across departments.
- **Raw material:** harness-local/corpus/real/live-2026-11-28.json (507 items, sha 7d67eadd…), the fullstory/measured corpora for long reads, and live AniList art with credits.
- **Method and tools:** harness-local/agent-workflow/art-exploration-method.md (essence, masters, 3 directions + a synthesis, thin/crowded/no-art states on A4 and phone, integrity and fill build checks), static HTML rendered to PNG, and manager art-direction review before any owner review.
- **Independent proof:** Owner visual review of each synthesis through `open` with a review guide. Each study's build checks (every item exactly once, in order, with contiguous text and a reported fill fraction) fail the build, independent of anyone's eye.
- **Rewritten ask:** For each archetype in today's plugins, produce a reviewed, owner-approved synthesis with its machine checks and an engine feed. Then a whole-issue study on live-2026-11-28 sets the department rhythm and the FormRoute interface.

## Budget
- The manager sets a proportionate budget and reviews scope, time, and cost as work proceeds.

## Exception policy
- on_verification_failure: retry_once_then_block
- on_seam_warning: recall_rules_then_continue

## Evidence plan
<!-- For non-trivial work, use evidence-discipline before implementation.
     Keep this proportional; for a mechanical task, say why it does not apply. -->

- **Consumer and outcome:** The FormRoute design and the owner's taste review use the results.
- **Plausible failure:** A render looks good but duplicates, drops or reorders real content, or hides thin data with padding.
- **Falsifier:** The integrity and fill build checks run on the real corpus, plus a manager pre-review of every PNG before the owner sees it.

## Plan
1.
2.
3.

## Progress
- <date>: <what happened, what was decided>

## Recall
### 2026-11-28T21:02:23+00:00 composition: RULE-006, INBOX, INBOX, INBOX, INBOX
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
