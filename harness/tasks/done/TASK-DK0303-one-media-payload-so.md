---
id: TASK-DK0303
title: "One media payload, so a page can read any medium"
owner: "Dhruv Khatod"
branch: ""
base: "e2499432f0a24157feea4ce78c5ae6a66a807249"        # HEAD sha at task creation; the gate diffs base..HEAD
status: ABANDONED
subproject: "ingestion"        # foundation | ingestion | composition | layout | onboarding
depends_on: []        # e.g. ["TASK-041"]
created: "2026-11-11"
updated: "2026-11-11"
---

## Goal

Every media item — a video, an episode, a podcast, an event — carries **one documented payload shape**, so a page reads a
medium without knowing which plugin produced it, and a new media plugin costs a mapping rather than a page change.

## Non-goals

- Any layout, block kind or reader change. The contract comes first; `TASK-DK0302` brings the first real sample.
- A new item type per medium. The envelope already carries `type`; this is about the `payload` inside it.
- Deciding what a media entry *looks* like (two shapes, art or text row: the owner's rulings, `TASK-DK0252`).

## Definition

**Reading.** Two media plugins exist and each invents its own payload:

| plugin | emits | fields it carries |
|---|---|---|
| `plugins/youtube/` | `type="video"` | `duration_s`, `thumbnails{}`, `channel`, `live`, `stats{}` |
| `plugins/anilist/` | its own type | `airingAt`, `episodes`, `siteUrl`, `status`, `format`, `coverImage`, `title` |
| `event` (first-party) | `type="event"` | `starts_at`, `location`, `date_text`, `timezone` |

And the SDK's envelope is explicit that this is deliberate — *"The envelope is closed; `payload` is free-form JSON owned by the
type"* (`plugins/sdk.py`, `Item`) — which is right for a plugin and wrong for a **page**: a page that can print a video cannot
print an episode without a second rule.

**Assumptions.** (1) One shape must cover a *medium* — art, creator, length, when it is available, where to open it — without
becoming a union of every API. (2) The owner's rulings constrain it: *two shapes* (with art, without art), *"out today", never a
countdown*, a future date printed as a date, the description **never printed**, and an entry never skipped for lacking art.
(3) A live music/airing schedule is the evidence for the forward look (`TASK-DK0276`), so "when" must be two facts: `available_at`
and `upcoming` — not one timestamp.

**Ambition.** Goal beyond the goal: the paper can answer *"what is on today, and what is coming"* for any medium, from any
source, because the shape speaks about the medium rather than about the API.

**Rewritten ask.** Propose the contract: the fields, which are required, which a page may print, and the mapping table from each
of the three payloads above. State what the contract **refuses to carry** and why (a description, a countdown, a score), and what
an existing consumer (`plugins/sdk.Item`, `intent.contract`, the reader) needs to change — or why nothing does.

**Owner ruling, 2026-11-11: no YouTube API key, and that must not matter.** *"Some ppl don't wanna give a youtube api key
like me, so just omit duration if that's the case."* So `length_s` stays **optional in every shape**, a media entry prints
without it, and no rule may gate on it. Measured alternative, so the field is not simply lost:

```
GET https://www.youtube.com/watch?v=<id>     (no key, no cookie, UA set, 1.4MB)
  → "lengthSeconds":"465"                     ← 7:45, in the page's player response
GET https://www.youtube.com/oembed?url=…      → title, author, thumbnail — no duration
```

So duration is recoverable without a key, at one request and ~1.4MB per video; `duration_source` says where a value came
from (`watch-page` | `api` | absent), and a fetch that fails never blocks ingest.

**Falsifiers.**

1. Each of the three payloads maps onto the contract with no field invented and none dropped silently — a table, every field,
   `mapped as` or `not carried, because`.
2. Every required field is obtainable by at least two of the three (a contract satisfied by one source is that source's shape).
3. The owner's four rulings appear as constraints on the contract, not as polish: two shapes, "out today" vs a date, description
   never printed, never skipped for lacking art.
4. It says what breaks if a plugin emits the old shape — the fallback, named.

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

1. Read the three payloads and the SDK envelope; list every field.
2. Write the contract with required/optional and the per-source mapping table.
3. Reconcile with `TASK-DK0302`'s real sample when it lands; state the consumer changes (or that there are none).

## Progress
- 2026-11-11: contract written from the three emitters: 2+2 required facts, three optional, art the
  only shape-switch. `itemtime.EVENT_TIME_KEYS` is named as the second rule it deletes. Nothing in
  `sdk.Item`, `intent.contract` or the reader needs to change; the change is each plugin's mapping,
  and DK0302's real sample is the reconciler.

## Recall
<!-- `harness recall --domain D --for TASK-DK0001` appends one `### ` line per domain.
     The gate (check --fail-on-seam) requires a line per touched seam domain. -->

## Artifacts

**What the envelope already carries, and the payload must not repeat.** `Item` has `type`,
`schema_version`, `external_id`, `title`, `url`, `published_at`, `payload`. So a media payload that
carries `title`, `url` or `published_at` is a second author for a fact the envelope owns — and both
`plugins/youtube` (`title`, `url`) and `plugins/anilist` (`title`, `siteUrl`) do exactly that today.

### The contract: `media@1`

Two required facts, three optional, one rule about art. All timestamps ISO-8601 UTC; every field is
present as a key (may be `null`), so a reader never asks whether a key exists.

| field | type | required | the page prints it as |
|---|---|---|---|
| `medium` | one of `video`, `audio`, `event` | **yes** | which shape's furniture applies (a play mark, a date, a room) |
| `available_at` | ISO-8601 UTC, or null | **yes** | the date, or nothing when null |
| `upcoming` | bool | **yes** | tense: `false` = "out today", `true` = the date as a date |
| `art` | `{url, w, h}` or null | optional | the picture shape when present, the text row when not |
| `creator` | string or null | optional | the maker's name (channel, artist, host) |
| `length_s` | int or null | optional | "24 min" |
| `where` | `{place, timezone}` or null | optional | an event's room and the zone its date is read in |

`medium` is required because a page must know which furniture it is drawing, and it is *derived*
(one line per plugin) rather than fetched. `available_at` and `upcoming` are required because "when"
is two facts: `available_at` is *when it is out*, `upcoming` is *which side of now it is*. One
timestamp cannot say both, and a page that infers `upcoming` from a clock it does not own prints a
countdown — the owner's ruling is "out today", never a countdown.

**Falsifier 2, checked:** the four required facts are obtainable from two of the three sources.
`medium` 3/3 (each plugin states it), `available_at` 3/3 (`published_at`/`actual_start`,
`airingAt`, `starts_at`), `upcoming` 3/3 (a future `airingAt`, `live.scheduled`, a future event
date), `art` 2/3 (thumbnails, `coverImage`; an event has none). `creator` is 1/3 and `length_s`
is 1/3 — so they are optional, and a contract that required them would be YouTube's shape.

**Art is optional, and the two shapes follow from it.** `art` present -> the picture shape (role-fixed
crop: video 16:9, portrait 4:5); `art` absent -> the text row. An entry is never skipped for lacking
art, so no field may be required *because* a shape needs it: `art` is the only field that changes
which shape prints, and it changes nothing else.

### The mapping: every field, mapped or refused

| source | field | mapped as |
|---|---|---|
| youtube | `duration_s` | `length_s` |
| youtube | `thumbnails{}` | `art` (the largest thumbnail, with its w/h) |
| youtube | `channel` | `creator` |
| youtube | `live` | part of `upcoming` (`live.scheduled` ahead => true) |
| youtube | `scheduled_start` / `actual_start` | `available_at` (actual, else scheduled, else `published_at`) |
| youtube | `title`, `url` | **not carried**: the envelope owns both |
| youtube | `stats{}` (views/likes/comments) | **not carried**: a source's telemetry, not content — `versions.py` already refuses to version it |
| youtube | `is_short`, `definition`, `dimension`, `projection`, `captions`, `licensed`, `region_blocked`, `license`, `embeddable`, `made_for_kids`, `privacy`, `tags`, `category*`, `topic_categories`, `default_language*`, `recording_date`, `recording_location` | **not carried**: API enums and licensing flags; a page cannot print one and the composer would have to learn each API's vocabulary |
| anilist | `airingAt` | `available_at` |
| anilist | `episodes` | not `length_s` (a count, not a length): carried as `episode {number, of_total}` for the record, not printed |
| anilist | `coverImage` | `art` |
| anilist | `siteUrl` | **not carried**: the envelope owns `url` |
| anilist | `title` | **not carried**: the envelope owns `title`; the episode's number is the payload's business |
| anilist | `status`, `format` | **not carried**: API enums; `status` folds into `upcoming` (`NOT_YET_RELEASED` => true) |
| event | `starts_at` | `available_at` |
| event | `timezone` | `where.timezone` |
| event | `location` | `where.place` |
| event | `date_text` | **not carried**: the source's own rendering of a date it also states; the page formats `available_at` in `where.timezone` |

### Refused, and why

- **a description, summary or synopsis.** The owner ruled it is never printed, and `content` already
  holds the text a page prints (YouTube builds `description_blocks` into it). A copy in the payload
  is a second author.
- **a countdown, `days_until`, any relative phrase.** "Out today", never a countdown; the date
  prints as a date, and a relative string is a sentence the engine did not write.
- **`score`, `stats{}`, ratings.** The promo lesson: a number the page cannot attribute to the
  material is the platform's opinion wearing the paper's voice.
- **a platform or brand name.** The item's `source` already says where it came from; a second
  spelling ("watch on YouTube") is advertising.
- **API vocabulary as keys (`airingAt`, `coverImage`, `thumbnails`, `starts_at`).** The point of the
  contract is one spelling; keeping the old key beside the new one is two contracts.

### What a consumer must change

- **`plugins/sdk.Item`: nothing.** The envelope is right and the payload is its typed content; this
  is the payload's contract, documented per type. No SDK field is added, no version bumped.
- **`intent.contract`: nothing yet, and that is the finding.** It reads no media payload today, so
  nothing breaks. It gains a reader when a page can print a medium; until then the contract is a
  promise, not a dependency.
- **`composition/itemtime.py`: one table to delete.** `EVENT_TIME_KEYS = {"event": "starts_at"}` is
  the second rule this task exists to remove: a consumer that learns a payload key per type. Under
  `media@1` the time axis is `available_at` for every medium, and `event_time_key` becomes
  unnecessary rather than extensible.
- **the reader: nothing.** It draws measured pages, and a page either prints a media row or does not.

**If a plugin emits the old shape** (no `media@1`), its items still print: `medium` absent means the
composer cannot pick media furniture, so the item falls back to its generic article row — the same
fallback unknown types already render through. That is a degradation, not a failure, and it is why
the mapping table above must be applied by each plugin in its own release rather than by the engine
guessing at keys.

**Reconciliation with `TASK-DK0302`:** its sample is the first non-imagined payload. The note is
written from the three emitters in the tree (`plugins/youtube`, `plugins/anilist`,
`plugins/all_events`); when DK0302's sample lands, a field it carries that is not in this table is a
field this table refused without evidence, and the table is the thing that changes.


## Claims
<!-- One row per claim. Every row needs a probe and a result. `not proved` is mandatory, even
     if it says "nothing beyond this row" - a claim without its negative is the defect this
     column exists to stop. `make audit-tasks` checks this file and every other.
     Legacy files still use the structured `- kind:` list below; both shapes are accepted. -->

| claim | probe | result | not proved |
|---|---|---|---|
| Three payloads disagree today, and one consumer already carries a per-type key table. | `grep -rn 'EVENT_TIME_KEYS' backend/app/composition/itemtime.py` -> `{"event": "starts_at"}` | 1 table, 1 entry, 3 shapes | DK0302's sample may add a fourth |
| Every field of every payload is mapped or refused with a reason (falsifier 1). | this note, "The mapping" | 3 sources, 21 youtube keys, 7 anilist, 4 event, each mapped or refused | the three are read from the tree, not from a live fetch |
| Every required field is obtainable from two of the three (falsifier 2). | the "Falsifier 2, checked" line | `medium` 3/3, `available_at` 3/3, `upcoming` 3/3, `art` 2/3 | `creator` and `length_s` are 1/3 and are optional for that reason |
| The owner's four rulings are constraints, not polish (falsifier 3). | `upcoming` (never a countdown), `art` optional (never skipped), no description field, two shapes | 4 of 4 | the page's rendering of them is DK0252's |
| A plugin on the old shape degrades rather than fails (falsifier 4). | "If a plugin emits the old shape" | generic article row, the existing unknown-type fallback | nothing enforces `media@1`; the mapping is each plugin's release |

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
- **Current state:** design note delivered; no code, no block kind, no plan field.
- **Next action:** reconcile against `TASK-DK0302`'s sample on landing, then one mapping task per
  plugin (youtube, anilist, all_events) and the `itemtime` table's removal.
- **PR:** none.
- **Merge commit:** none.

## Verification

``` bash
make verify-fast
```

## Abandoned
Abandoned 2026-11-15: expired composition direction (docs/README.md).
