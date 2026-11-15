---
id: TASK-DK0308
title: "A fact has a route hierarchy, and the payload says which route it came from"
owner: "Dhruv Khatod"
branch: ""
base: "6924a11061ec2d8df11879cb6071c74d8a244e29"        # HEAD sha at task creation; the gate diffs base..HEAD
status: ABANDONED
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
- 2026-11-11: policy written. Per field, three route classes, one provenance shape (retiring
  `duration_source`), a split failure rule keyed on the field class, and a seven-number budget. The
  two worked examples are the measured YouTube duration and the AniList fallback.

## Recall
<!-- `harness recall --domain D --for TASK-DK0001` appends one `### ` line per domain.
     The gate (check --fail-on-seam) requires a line per touched seam domain. -->

## Artifacts

**The hierarchy is per field, and that is the argument.** A per-source hierarchy needs one winner
per plugin, so the watch page that answers a duration would have to beat the feed that already
answered the title - a contest between routes for fields they do not share. Per field, each fact has
its own ordered list and the routes never compete: the feed answered `title`, `url`, `published_at`;
the item page answered `length_s`; a scrape may answer `art`. The unit of policy is
`(field, route)`, and the unit of failure is `(field)` too.

### The ordered routes, per field class

| class | fields | route 1 | route 2 | route 3 |
|---|---|---|---|---|
| **identity** | `title`, `url`, `published_at`, `author` | the source's feed / API | — | — |
| **body** | the content blocks a page prints | the source's feed / API | — | — |
| **measure** | `length_s` | the feed, if it states it | the item's own page, JSON or oEmbed (`ctx.http`) | `ScrapeRecipe` `mode: http` |
| **art** | `art {url,w,h}` | the feed's field | oEmbed / page JSON | `ScrapeRecipe`, `mode: http` then `render` |
| **classification** | category, medium, `where` | the feed / API | the item's page | `ScrapeRecipe` `mode: http` |

Two rules make the table honest:

- **A field with one route is given no invented second.** Identity and body have exactly one: a
  scraped title or a scraped body is a second author for a fact the source already published, and
  the crawler this policy must not become. Route 2 exists only for a *decoration the feed omits*.
- **Route 3 is a last resort, never a preference.** Nothing is scraped that route 1 or 2 carries
  (the task's non-goal), and `render` is allowed only when `http` cannot answer the field at all -
  never to "try harder" after a successful http fetch found nothing.

### Failure semantics: the field class decides, not the route

| what is missing | what happens | what the record says |
|---|---|---|
| a **body** block | the item **fails** - a story with no body is a hole the paper cannot print | `TypedFailure("item.no-body")` naming the item, the route refused, and the field; the edition holds it with `held.not-in-this-edition` |
| a **decoration** (`length_s`, `art`, category) | **silent**: the key is `null` and the entry prints | provenance `route.absent` for that field, so a critic can count "3 of 40 items printed without a duration" |

So a route failure costs only *its* fields (falsifier 3): if the item page 500s, `length_s` is null
and the title, url and date from the feed still print. The one asymmetry - body - is a property of
the field class, not of the route: no amount of route escalation may manufacture a body, and no
decoration may ever fail an item.

### Provenance: one shape, every field

It lives in the **payload**, not the plan: it is an ingestion fact about how a source was read, and
a page never prints it (a reader may, later, as a credit line).

```json
"payload": {
  "length_s": 465,
  "provenance": {
    "length_s": {"kind": "route", "code": "route.item-page",
                 "params": {"key": "lengthSeconds", "status": 200}},
    "art":      {"kind": "route", "code": "route.absent",
                 "params": {"field": "art", "tried": ["feed", "item-page"]}}
  }
}
```

`code` is one closed set - `route.feed`, `route.item-page`, `route.scrape-http`,
`route.scrape-render`, `route.absent`, `route.failed`, `route.retry` - so all three routes answer in
one vocabulary, and `DK0307`'s `duration_source` becomes `provenance.length_s.code` instead of a
field of its own. `params` is free where the reason shape's params are free: the JSON key, the
selector, the oEmbed provider, the HTTP status.

### The budget is a number

| scope | number | why this number |
|---|---|---|
| per item, non-feed requests | **2** (one item page, one scrape) | the two routes after the feed; a third is the crawler |
| per item, `render` | **1** | a browser page is the expensive route (`DEFAULT_TIMEOUT_MS` is 120s in `fetch/render.py`); one is a ceiling, not a plan |
| per item, retries | **1**, only on a typed cause (429, 5xx, timeout), recorded as `route.retry` with `why` | "no route may be retried without a reason" - a retry is a cost, so it needs a cause in the record |
| per fetch, item-page requests | **one per item, no more than the fetch's item count** | 40 items = 40 page reads worst case; the fetch already bounds items |
| per fetch, renders | **5** | renders are shared browser work; five keeps a 40-item fetch from being a browser sweep |
| per fetch, decoration wall clock | **20s**, then decorations stop and are `route.absent` | a paper that misses its window to decorate is a paper nobody reads |
| per recipe | the existing `scrape.MAX_LIMIT` (200) still binds | the policy does not widen an existing ceiling |

All seven are config with defaults; `app/fetch/` keeps its SSRF, body-size and browser-cost rules -
this is a policy *over* them, never a bypass.

### Two worked examples

**YouTube duration - the feed cannot, the page can.** Field `length_s`. Route 1 is the feed/API
snippet, which carries no duration (measured: the watch page has `"lengthSeconds":"465"` in its
`playerResponse`, no key, no cookie). Route 2: `GET` the item's own URL with `ctx.http`, read the
key, `length_s: 465`, provenance `route.item-page {key: "lengthSeconds"}`. Route 3 never runs: a
scrape for a key that one page read already answers is exactly the "try harder" this policy
forbids. If YouTube changes the shape, `route.absent`, `length_s: null`, and the row prints without
a length.

**AniList episode - the API can, the page is the fallback.** Field `available_at` (and `episode`).
Route 1 is the GraphQL query (`airingAt`, `episode`, `episodes`), which answers both. If the
`Page` query fails or is rate-limited (a typed cause), route 2 is the show's own page - static
HTML, so `mode: http`, and **`render` is not allowed for this field**: if http cannot answer it,
the gap is admitted. Route 1 answering is the normal case; the fallback exists because an API is a
third party with a rate limit.

### What code the policy needs, and what it must not become

- **A declarative route list in the plugin** (`field -> ordered route names`), expressible in
  `plugins/sdk.py` beside `ScrapeRecipe` - the plugin still owns its network via `ctx.http`.
- **One resolver in the ingestion path** that walks a field's list, writes `provenance`, enforces
  the budget, and raises `item.no-body` for the body class. No new fetcher, no new HTTP client.
- **`duration_source` is retired** in favour of `provenance.length_s.code` (`DK0307`).

Refused, named so they are not built by accident: link-following, pagination or listing traversal
inside a route (discovery stays the recipe's existing job); any route for a field that has one
(identity, body); a render to "confirm" an http answer; a retry without a typed cause; a per-source
hierarchy (it is per field); and any bypass of `app/fetch/`'s SSRF, body-size or browser-cost
rules.


## Claims
<!-- One row per claim. Every row needs a probe and a result. `not proved` is mandatory, even
     if it says "nothing beyond this row" - a claim without its negative is the defect this
     column exists to stop. `make audit-tasks` checks this file and every other.
     Legacy files still use the structured `- kind:` list below; both shapes are accepted. -->

| claim | probe | result | not proved |
|---|---|---|---|
| The three routes exist and the policy does not. | `grep -rn "ScrapeRecipe" backend/app/plugins/recipe.py` -> `mode: http|render`; `EVENT_TIME_KEYS`-style per-type tables elsewhere | 3 routes, 0 provenance fields | no route has been exercised end to end by this note |
| One shape names the route for every field (falsifier 1). | note, "Provenance" | 7 codes, one key `payload.provenance` | `duration_source` is still in `DK0307` until that task lands |
| A field with one route has no invented second (falsifier 2). | the route table | identity and body: 1 route; measure/art: 3 | a source whose feed carries a duration would legitimately use route 1 |
| A missing body fails the item; a missing decoration does not (falsifier 4). | note, "Failure semantics" | `item.no-body` vs `route.absent` + a printed row | the typed failure needs a code registered when the code lands |
| The budget is numbers, per item and per fetch (falsifier 5). | note, "The budget is a number" | 2 / 1 / 1 / 1-per-item / 5 renders / 20s / `MAX_LIMIT` 200 | 20s and 5 are proposals, not measurements |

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
- **Current state:** design note delivered; no code.
- **Next action:** the SDK gains the route list, ingestion gains the resolver, and `DK0307` drops
  `duration_source` for `provenance`.
- **PR:** none.
- **Merge commit:** none.

## Verification

``` bash
make verify-fast
```

## Abandoned
Abandoned 2026-11-15: expired composition direction (docs/README.md).
