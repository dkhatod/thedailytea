---
id: TASK-DK0270
title: "Closing furniture is excluded, not printed as a page"
owner: "Dhruv Khatod"
branch: ""
base: "c933fa7f096ae817539d717cfb139160296041d3"        # HEAD sha at task creation; the gate diffs base..HEAD
status: NOT_STARTED
subproject: "composition"        # foundation | ingestion | composition | layout | onboarding
depends_on: []        # e.g. ["TASK-041"]
created: "2026-11-11"
updated: "2026-11-11"
---

## Goal

A `closing` segment never reaches a page. Its blocks are recorded as exclusions with a structured reason, so a
reader does not meet the platform's own furniture ("Leave a comment", "Share", "Subscribe now", promo blurb lines)
as prose, and `long-read` A4 loses the page that held nothing else.

## Non-goals

- The promo lines **inside** the lead (`long-read` item 0 blocks 1–5). The frozen material keeps no `href`, so a
  link-line rule cannot fire on it; that is an ingestion question, named separately.
- The typographic role of a section mark ("1 — Sacred margins" prints at body size). Structurally recognised, visually
  undecided: a craft-layer task, not this one.
- Whether any closing furniture should print anywhere. It should not; the close page already says "Not in this edition".

## Definition

**Reading.** The closing segment of a newsletter item — the platform's own UI and promo copy ("Leave a comment",
"Share", "Subscribe now", four blurb lines) — is recognised by `segments.py` (`boundary.closing`, 7 blocks in
`long-read` item 0) and then **printed as a page of its own**: `long-read` A4 page 11 holds exactly blocks 43–49.
The owner's standing ruling is that promotional copy is excluded with its reason recorded. So the segment is
labelled correctly and printed anyway.

**Assumptions.** (1) The exclusion machinery already exists and is the right home: `segments.excluded()` produces
`Exclusion` rows, `contract.exclusions` carries them, and accounting already requires `source = printed + excluded`
(`body.excluded-and-printed`, `body.omitted`). (2) Closing furniture is excluded, not restyled — the close page
already says "Not in this edition". (3) The anchored `CLOSING_MARKER` list is the vocabulary and stays the single
copy (a test reads the workbench's `CHROME`).

**Ambition (be-ambitious).** Goal beyond the goal: the edition stops paying a page for the platform's furniture, and
the ledger proves the removal — a reader never sees "Subscribe now", and the record says why it is gone. What a top
practitioner would do: reuse the one exclusion rule rather than adding a second, and assert the *accounting*, not just
the absence.

**Rewritten ask.** Make a `closing` segment an exclusion with a reason, so its blocks never reach a page; keep the
anchored list as the only vocabulary; assert that `long-read` A4 loses its all-furniture page, that every closing
block appears in `exclusions` and in none in `printed`, and that the ledger stays whole.

**Non-goals.** The promo lines *inside* the lead (blocks 1–5: "Mach 3+ city intel…", "Give a gift subscription") — the
frozen material keeps no `href`, so a link-line rule cannot fire on it; that is a separate task and an ingestion
question. Section marks printing at body size ("1 — Sacred margins") — a typographic question, also separate.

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
1.
2.
3.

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
