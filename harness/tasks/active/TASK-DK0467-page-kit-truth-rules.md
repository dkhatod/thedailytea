---
id: TASK-DK0467
title: "Page kit truth: rules honor tone, reading order, two grounds, a code cut"
owner: "Dhruv Khatod"
branch: ""
base: "26e1e9e4375919f3d1da61b4d28a7afab9068395"        # HEAD sha at task creation; the gate diffs base..HEAD
status: NOT_STARTED
subproject: "composition"        # foundation | ingestion | composition | layout | onboarding
depends_on: ["TASK-DK0449"]        # e.g. ["TASK-041"]
created: "2026-11-23"
updated: "2026-11-23"
---

## Goal

The page kit prints what the plan says. Rules honour their tone (hairlines in soft ink). Two-column flow never reads across an end block. No double-stacked rules. Folios never wrap on the phone. The masthead baselines align. Every Look has distinct stock and paper (Daylight gets a sand stock). Code is set in a self-hosted monospace cut, inline. Desk colour signatures exist as a mockup for the owner.

## Non-goals

The gold text decision is already made (§6c); this task builds it with `critic.text_contrast`. Selection belongs to DK0466 and furniture words to DK0454.

## Definition
<!-- Read .agents/skills/be-ambitious/SKILL.md before you fill this in: the seven
     fields below are its output plus the four rules in AGENTS.md "Before you
     start", not a form to guess at. Fill it before Plan and do not start work
     until every field is answered. A task without a Definition is a request, not
     a task. Routine work still gets one line per field, plus one sentence saying
     why it is routine. -->
- **Assumptions and readings:** Verified: `Primitive.svelte:135` draws rules in `palette.ink` whatever their tone; Daylight's `stock` equals its paper `#f2eee4`; `paper.json` has no monospace cut. The reading-order and end-block collision (heavy p16), the double rules (live p06), the phone folio wrap and the 7 px masthead sag come from the review and are not yet measured.
- **Questions asked:** the owner answered eight on 22 Nov 2026 after the r11 reader review; they are recorded in ADR-0088 a10 §6d.
- **Beyond the ask:** Each defect becomes a critic or page-kit invariant (rule tone, stock ≠ paper, contrast, primitive box collision, folio fits on one line), so a future Look cannot regress.
- **Raw material:** `harness-local/corpus/real/*.json` (the live day has 322 items from 19 sources), `harness-local/review/*-desks.json`, `harness-local/review/shots/r11-baseline/`, and the r11 reader review that the owner pasted on 22 Nov (findings quoted in the Plan below).
- **Method and tools:** red-first tests on the named mechanism, then a corpus survival table by source (before/after) over all six corpus days, plus r11-w3 contact sheets against r11-baseline.
- **Independent proof:** Geometry probes over every r11 page (collision, wrap and baseline deltas) are 0 after the change; contrast is computed per primitive by the browser; the owner compares the contact sheets visually.
- **Rewritten ask:** Make the page kit truthful and the Looks two-grounded per ADR-0088 a10 §6c/§6d, guarded by critic invariants, and give the owner a desk-signature mockup to choose from.

## Budget
- The manager sets a proportionate budget and reviews scope, time, and cost as work proceeds.

## Exception policy
- on_verification_failure: retry_once_then_block
- on_seam_warning: recall_rules_then_continue

## Evidence plan
<!-- For non-trivial work, use evidence-discipline before implementation.
     Keep this proportional; for a mechanical task, say why it does not apply. -->

- **Consumer and outcome:** the reader's printed paper on all six corpus days.
- **Plausible failure:** a fix that is green on fixtures but changes nothing on the real corpus, or a pin that is rebaselined without a cause.
- **Falsifier:** the before/after survival or geometry tables from the real bundles.

## Root causes from the reviewer (23 Nov; write red-first tests from these)
- **Masthead/kicker 7 px sag** (live A4 p01, primitives 01/02 y=159/166, 07/08 y=309/316):
  `flow/furniture/cover_air.py` `spread()` adds `extra * index` per flattened part, so a row's
  right child drops by `extra` below its left sibling. Spread by distinct y band, not by index.
- **Double rules** (live A4 p06): the `brief-row` block ends with its own rule, and
  `flow/spine.py` ~193-204 appends a `foot_rule` per column without dropping the last cell's
  trailing rule. Gaps of 10/17/37 px, and 2 px bars where the column meets the datum.
- **0 px rule-to-cap** (live p06, rule [49] bottom 652, item [50] at 652): the `_fill`
  fallback in `spine.py` ~308 sets the lead to 0 instead of `page.band_gap_px`.
- **Jackknife** (heavy p15/16, primitives [20:28]): a 447 px single-column head (picture,
  title, credit, deck) plus 2 orphan body lines, then a 507 px jump up to column 2. In r11 the
  end block sat 24 px under the mid-sentence orphan. Rule: a feature head that tall spans both
  columns (or the picture does), and an end block never sits under an unfinished column.
- **Phone folio wrap** (live phone p01): four equal 85 px boxes out of 342; "THE DAILY TEA"
  needs 97 px and "COVER · SECTIONS" 115 px. Size the folio by content; template ids
  ("COVER · SECTIONS") are furniture the reader should not see (DK0454).

## Plan
1. Mockup: `desk-signatures.html` with 3 options (owner visual).
2. `looks.json`: text accent per ground (§6c) plus a distinct stock for Daylight; `critic.text_contrast` and `stock != paper`.
3. Rules honour tone; fix the double rules on the briefing grid.
4. Column flow: an end block never sits under a mid-sentence column.
5. Folio and masthead geometry on the phone.
6. Monospace cut (OFL woff2, about 60 KB), inline code tint.
Order: the mockup now; the rest after Ledger9 commits (it owns the styles and critic).
3.

## Progress

- 2026-11-23 (OakNova): **Spine landed** (SpineLand): cover rows share a baseline, one rule closes a spine band (151 same-item doubles -> 0), no row with a 0 px lead; 7 front hashes moved with y-only diffs (`evidence/spine/front-diff-land-8f0d2eeb.json`). Gate: verify-fast backend 3245 passed. Left: the jackknife (A+D), `pour._begin` (25 cross-item doubles), 9 cover:list 0 px contacts; partial attempt in `evidence/spine/partial-jackknife-78534dfa.diff`.

- 2026-11-23 (OakNova): **Grounds landed.** Each Look has two grounds and a text-safe accent on paper (`accent_paper`; Cover Look rust `#9b5a33`, owner); Daylight sand stock `#e6d8b6` on alabaster `#f9f6ef`; rules carry tone; the muted ink is stated in the plan (`muted_stock`); `critic/contrast.py` refuses text under 4.5:1 (3:1 display). Live day: 48 sub-floor text items -> 0. Gate: verify-fast in /tmp/oak-gate2 at 78534dfa plus the patch: backend 3220 passed, pyrefly 0, 13 contracts kept, sizes 0 problems; main tree svelte-check 0, vitest 1486 passed; `make docs-openapi` shows no drift. Not run: Playwright e2e. Shots: `harness-local/review/shots/grounds/` (owner reviewed and approved 23 Nov).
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
