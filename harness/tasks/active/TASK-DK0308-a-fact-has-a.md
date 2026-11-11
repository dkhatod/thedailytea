---
id: TASK-DK0308
title: "A fact has a route hierarchy, and the payload says which route it came from"
owner: "Dhruv Khatod"
branch: ""
base: "6924a11061ec2d8df11879cb6071c74d8a244e29"        # HEAD sha at task creation; the gate diffs base..HEAD
status: NOT_STARTED
subproject: "ingestion"        # foundation | ingestion | composition | layout | onboarding
depends_on: []        # e.g. ["TASK-041"]
created: "2026-11-11"
updated: "2026-11-11"
---

## Goal

Every field of an ingested item is fetched by the **first route that can answer it**, in a stated order, and the payload says
which route answered. A route that fails costs the field, not the item — and the record says so.

## Non-goals

- A new network policy. `app/fetch/` owns SSRF, body size and browser cost; a route uses it.
- Scraping something a feed already carries. The hierarchy exists for gaps, not for preference.
- Any layout or composer change: this is ingestion.

## Definition

**Reading.** The owner's proposal, after the duration gap: *"the backup for all sources should be to use scrapling if the main
one doesn't work… we can have a hierarchy for scrapers."* The evidence is in three places already:

| route | what it answers | where it lives |
|---|---|---|
| the source's own feed / API | title, url, date, author, body | `plugins/feedparse.py`, `plugins/anilist/`, `plugins/youtube/` |
| the item's own page, JSON or oEmbed | a field the feed omits — **duration**: `"lengthSeconds":"465"` measured on a watch page, no key, no cookie | plain `ctx.http` |
| a declarative scrape (`ScrapeRecipe`, `ScrapeField`, `mode: http|render`) — ADR-0069 | fields a listing page carries, when there is no feed | `plugins/recipe.py`, `app/fetch/scrape.py`, `app/fetch/render.py` (scrapling) |

So the machinery exists and the **policy** does not: today a plugin decides per source, ad hoc, and the payload does not say which
route produced a fact. `duration_source` in `TASK-DK0307` is the first instance of the shape, invented for one field.

**Assumptions.** (1) The hierarchy is **per field**, not per source — the feed gave title, url and date; the watch page gave
duration; a scrape may be needed for a thumbnail. (2) A missing **body** is loud (a story with no body is a hole); a missing
**decoration** (duration, category, stats) is silent and the entry prints. (3) Every route is bounded: a per-item budget, a
per-fetch ceiling, and no route may be retried without a reason. (4) The plugin boundary holds: network only via `ctx.http`.

**Ambition.** Goal beyond the goal: a source can be added by writing a route list, not a fetcher, and a payload always answers
*"how do we know this?"*

**Rewritten ask.** Propose the hierarchy: the ordered routes, which fields each may answer, what happens when a route fails or
answers nothing, where the per-field provenance lives in the payload, and what the fetch budget is. Map the three existing
routes onto it with two worked examples — the YouTube duration (feed cannot, page can) and an AniList episode (API can,
page would be the fallback). Then say what code the policy needs, and what it must not become.

**Falsifiers.**

1. Every field the payload carries names the route that answered it, in one shape across all three routes.
2. The order is stated per field, and a field with one route is not given an invented second.
3. A failed route costs only its fields: the entry prints, and the record names the failure and the route.
4. A missing **body** is a typed failure that fails the item, not a decoration that is silently absent — the two cases are
   distinguished in the design.
5. The budget is a number, and it is enforced per item and per fetch.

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

1. Read the feed, page and recipe routes; list what each can answer.
2. Write the ordered hierarchy per field, the failure semantics, the provenance shape and the budget.
3. Work the two examples through it; name the code the policy needs.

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
