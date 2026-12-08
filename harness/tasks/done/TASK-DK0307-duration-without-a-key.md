---
id: TASK-DK0307
title: "Duration without a key, and nothing gates on it"
owner: "Dhruv Khatod"
branch: ""
base: "9f045a61d9b61f0848f6e89fba3bb0020ce415cb"        # HEAD sha at task creation; the gate diffs base..HEAD
status: ABANDONED
subproject: "ingestion"        # foundation | ingestion | composition | layout | onboarding
depends_on: []        # e.g. ["TASK-041"]
created: "2026-11-11"
updated: "2026-11-11"
---

## Goal

A video's length is recovered **without an API key**, recorded with where it came from, and its absence never costs a
reader the entry.

## Non-goals

- Requiring a key. The owner will not supply one, and the paper must not depend on it.
- Fetching duration for every item ever ingested — the pass is bounded and opt-in.
- Any layout change. The look already prints **or omits** the length; that is the existing two-shape rule.

## Definition

**Reading.** `TASK-DK0302` ingested 15 real videos and `duration_s` was `null` on **all 15** — the RSS feed carries no length.
The owner's ruling, 2026-11-11: *"some ppl don't wanna give a youtube api key like me, so just omit duration if that's the
case."* And a measurement, so the field is not simply lost:

| route | gives | cost |
|---|---|---|
| `GET youtube.com/watch?v=<id>` (no key, UA set) | `"lengthSeconds":"465"` in the page's player response | one request, ~1.4 MB |
| `GET youtube.com/oembed?url=…` | title, author, thumbnail — **no duration** | one small request |
| RSS feed (today's route) | nothing | — |

So duration is recoverable without a key. The risk is volume: 1.4 MB per video and rate limits, so the pass must be
**bounded and opt-in**, and a failure must be silent about the entry and loud in the report.

**Assumptions.** (1) The player response is YouTube's own HTML, not an API: no key, no cookie, but it may change and it may
serve a consent page in some regions — hence `duration_source`. (2) A duration is **decoration on a row**, never a gate:
`media@1` already makes `length_s` optional and every falsifier keeps that. (3) The plugin owns the fetch; the composer must
never make a network call.

**Ambition.** Goal beyond the goal: a reader sees *"7:45"* on a video row without the owner handing a credential to anyone —
and sees the entry anyway when the number cannot be had.

**Rewritten ask.** Add an opt-in duration enrichment to the youtube plugin: for the newest N items of a fetch, read
`lengthSeconds` from the watch page, write `duration_s` and `duration_source: "watch-page"` into `video`, and leave the
field absent otherwise. Bound the pass (a configured `duration_limit`), reuse the plugin's own HTTP context, and make a
failure a typed non-fatal outcome.

**Falsifiers.**

1. A real fetch with the enrichment on writes `duration_s` for the newest N items, with `duration_source: "watch-page"`, and
   the value matches the page (465 for the sample video).
2. With the enrichment off, or when the page refuses, the payload has **no** `duration_s` key — not `null`, not zero — and
   the ingest succeeds.
3. `duration_limit` bounds the number of extra requests, asserted by counting them.
4. The plugin boundary holds: network only via the plugin's `ctx.http`, no services, no DB.
5. A media entry with no duration still prints (the `TASK-DK0305` media path is the witness).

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

1. Read `plugins/youtube/`'s fetch context and config schema; add `duration_limit` (default 0 = off).
2. Fetch the watch page for the newest N, parse `lengthSeconds`, write `duration_s` + `duration_source`.
3. Assert the five falsifiers; report the measured values for the sample video.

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

## Abandoned
Abandoned 2026-11-15: expired composition direction (docs/README.md).
