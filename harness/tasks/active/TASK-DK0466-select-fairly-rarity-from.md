---
id: TASK-DK0466
title: "Select fairly: rarity from pool dates, penalties that persist, no Short heroes"
owner: "Dhruv Khatod"
branch: ""
base: "26e1e9e4375919f3d1da61b4d28a7afab9068395"        # HEAD sha at task creation; the gate diffs base..HEAD
status: READY_FOR_REVIEW
subproject: "composition"        # foundation | ingestion | composition | layout | onboarding
depends_on: ["TASK-DK0449"]        # e.g. ["TASK-041"]
created: "2026-11-23"
updated: "2026-11-23"
---

## Goal

On every corpus day, selection is fair by the rules in ADR-0088 a10 §6d. Rarity comes from each source's own pool dates. Variety penalties persist across the pooled desk loop and never clamp to a tie. Equal reading candidates prefer substance over brevity. A Short is never a hero. A long piece can lead as a preview. Every followed source that lost is named in More.

## Non-goals

Paper memory (DK0464), the per-source cap and your shows (DK0465), commerce classification (DK0451), and page styling (DK0467).

## Definition
<!-- Read .agents/skills/be-ambitious/SKILL.md before you fill this in: the seven
     fields below are its output plus the four rules in AGENTS.md "Before you
     start", not a form to guess at. Fill it before Plan and do not start work
     until every field is answered. A task without a Definition is a request, not
     a task. Routine work still gets one line per field, plus one sentence saying
     why it is routine. -->
- **Assumptions and readings:** The r11 review's mechanisms are real. Verified in code on 22 Nov: `desk_plan._select_desks` calls `select()` fresh in each iteration of `while remaining > 0`; `select._best` uses `max(0, points - penalty)`, then `-_minutes`; the YouTube plugin sets `is_short`, and nothing in `backend/app/curated` reads it. The reviewer measured on 23 Nov that 9 of 19 live features have weight 0 (`harness-local/review/live-2026-11-16-desks.json` editorial.features[10:19]: 7 readings + 2 notices, including the 55-min OpenAI interview as a preview and two 1-min BBC Shorts). This is the red-first fixture.
- **Questions asked:** the owner answered eight on 22 Nov 2026 after the r11 reader review; they are recorded in ADR-0088 a10 §6d.
- **Beyond the ask:** A survival-by-source table becomes a permanent Judge check: no source that posted this week, and that a fresh source of the same cadence would beat, is silently absent; each loss carries a structured reason.
- **Raw material:** `harness-local/corpus/real/*.json` (the live day has 322 items from 19 sources), `harness-local/review/*-desks.json`, `harness-local/review/shots/r11-baseline/`, and the r11 reader review that the owner pasted on 22 Nov (findings quoted in the Plan below).
- **Method and tools:** red-first tests on the named mechanism, then a corpus survival table by source (before/after) over all six corpus days, plus r11-w3 contact sheets against r11-baseline.
- **Independent proof:** The corpus survival table: Astral Codex Ten, Platformer and Veritasium items from the past 3 days reach a front or a named More line on the live day; no Short is a hero on any day; the heavy day's lead is not the deals list. Existing pinned plans change only with a stated cause.
- **Rewritten ask:** Make the editor pick fairly per ADR-0088 a10 §6d, prove it with a per-source survival table across six days, and leave a Judge check that keeps it true.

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

## Plan
1. Rarity: `source_cadence` measured from pool dates (median interval), so the signal fires with a structured reason.
2. The pooled loop carries penalties; no clamp to 0; among equal readings, the larger substance wins.
3. Facts carry `is_short`; the editor bars Shorts from hero and cover; the Watching Shorts strip; (the per-source 'Include Shorts' setting is deferred by the owner; do not build it).
4. A long lead prints as a preview (it needs DK0453 phase 2 breaks).
5. More names lost sources by voice, then a 'Quiet:' line listing every silent source.
6. A Judge survival-by-source check.
Order: after Ledger9 (DK0449) commits, because it owns `desk_plan.py`.
FairFinish follow-through (23 Nov): (7) red-first guard for a card whose only picture is already drawn, so `box_of` never takes an empty list; (8) add `Placement.net_weight` and compare cross-desk offers by net, with a red-first test for both; (9) re-pin the six cover fronts and four corpus measures to the Fair selection, each with one traced cause; align the picture-cover test with the rule that a refused picture takes the type cover.

## Progress
- 23 Nov: Fair landed rarity, persistent penalties and substance. FairFinish landed the empty-card guard and net offer comparison; all three new tests were red before the fixes. Pinned corpus values moved from one cause: the new feature sets on the two 16 Nov days. Re-pinned with that cause; all named gates pass.

## Recall
<!-- `harness recall --domain D --for TASK-DK0001` appends one `### ` line per domain.
     The gate (check --fail-on-seam) requires a line per touched seam domain. -->

## Artifacts
- Patch: `harness-local/agent-workflow/evidence/fair/patch.diff` against 78534dfa.
- Evidence: `harness-local/agent-workflow/evidence/fair/` (survival, fronts, pins and probe logs).

## Claims
<!-- One row per claim. Every row needs a probe and a result. `not proved` is mandatory, even
     if it says "nothing beyond this row" - a claim without its negative is the defect this
     column exists to stop. `make audit-tasks` checks this file and every other.
     Legacy files still use the structured `- kind:` list below; both shapes are accepted. -->

| claim | probe | result | not proved |
|---|---|---|---|
| A second card for one picture prints no empty box. | `uv run pytest backend/tests/test_curated_fair_finish.py -q` | 3 passed; the card test raised IndexError before the guard | Other empty-card sources beyond a duplicate picture |
| Cross-desk offers compare unclamped nets. | same test, plus `evidence/fair/fronts-before.json` vs `fronts-after.json` | Both net tests red before the change; 18 composed plans byte-identical after it | No corpus day produces a negative-net winning offer, so the corpus cannot show the change |
| The edited days still pass every pinned corpus check. | `uv run pytest backend/tests/test_curated_variety.py backend/tests/test_curated_covers.py backend/tests/test_curated_editors_read.py backend/tests/test_curated_editors_read_corpus.py -q` | 67 passed, 5 xfailed; eight front hashes and four distances re-pinned with one traced cause | Sealed days are not touched; two owner verdict skips remain |
| Platformer, Veritasium and Blackbird Spyplane now reach a front. | `evidence/fair/survival-final-clean2.json` -> `by_source` | 0/1, 0/1, 0/8 -> 1/1, 1/1, 1/8 on live-2026-11-16-desks; hnrss 6 -> 4 on live and fullstory | Open corpus only; the answer key for a Judge verdict is absent |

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
- **Current state:** patch delivered; manager owns the status change.
- **Next action:** merge the patch into the moving HEAD and re-run the full gate once.
- **PR:** not opened by this lane.
- **Merge commit:** none yet.

## Verification

``` bash
make verify-fast
```
