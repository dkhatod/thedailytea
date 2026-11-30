---
id: TASK-DK0509
title: "A refused picture or a transcript never earns a hero"
owner: "Dhruv Khatod"
branch: "lane/eligibility"
base: "d9a94671b31456b9aecac64c0297b997bd34f98f"        # HEAD sha at task creation; the gate diffs base..HEAD
status: IN_PROGRESS
subproject: "composition"        # foundation | ingestion | composition | layout | onboarding
depends_on: []        # e.g. ["TASK-041"]
created: "2026-11-30"
updated: "2026-11-30"
---

## Goal

A refused picture never fills a hero slot and a transcript never fills a long read or a reading-page feature. Both stay in the paper as rows with structured reasons, and the real morning reels prove the change.

## Non-goals

No new refusal code, no new dependency, no change to item selection scores, no layout or font change, no edit to the shared checkout, and no full verification gate in this lane.

## Definition
<!-- Read .agents/skills/be-ambitious/SKILL.md before you fill this in: the seven
     fields below are its output plus the four rules in AGENTS.md "Before you
     start", not a form to guess at. Fill it before Plan and do not start work
     until every field is answered. A task without a Definition is a request, not
     a task. Routine work still gets one line per field, plus one sentence saying
     why it is routine. -->
- **Assumptions and readings:** "Hero" means lead, feature still, cover plate, cover inset, desk hero, marquee and opener picture; the item stays printable as a row. Style data means the file-backed chrome JSON and style reason sentences.
- **Questions asked:** The manager ruled: 1a data chrome families, 2a one editor predicate in `editor/eligibility.py`, 3a ten real days plus two nightly days, false-positive count on every other lead picture, and a list of cases only a pixel fact would catch.
- **Beyond the ask:** Report which chrome needs pixel measurement, so picture facts step 4 has real cases instead of a guess.
- **Raw material:** The 28 November nightly reel PNG, the pinned corpus days, the built `PictureFacts` and `form_of` output, `facts/picture_chrome.json`, `design §5/§14`, ADR-0088 amendment 22.
- **Method and tools:** Fail first with tests on the three real pictures and the real transcript; add JSON rules; add one editor predicate; focused pytest, ruff, Pyrefly, reel under the heavy lock.
- **Independent proof:** Reel frames and reason-code diff on twelve days, a non-chrome lead count that does not fall, and a two-seed byte guard on unaffected editions.
- **Rewritten ask:** Refuse the three real chrome families in picture data, exclude transcripts from features and long reads in one editor rule, and prove both on the real reel without demoting photographs.

This is a bounded engine fix: one rule, two data files, and evidence on real days.

## Budget
- The manager sets a proportionate budget and reviews scope, time, and cost as work proceeds.

## Exception policy
- on_verification_failure: retry_once_then_block
- on_seam_warning: recall_rules_then_continue

## Evidence plan
<!-- For non-trivial work, use evidence-discipline before implementation.
     Keep this proportional; for a mechanical task, say why it does not apply. -->

- **Consumer and outcome:** The editor's feature and lead records, the long-read record, and the printed hero pictures in the reel.
- **Plausible failure:** A name rule refuses a real photograph, or a transcript leaves Long reads and disappears instead of reaching More.
- **Falsifier:** Before the fix, the three real pictures print as heroes and the Anthropic transcript is a feature; after it, none do, every other lead stays eligible, and the transcript carries a reason in the rundown.

## Plan
1. Write failing tests from the real reel cases and a false-positive census of non-chrome lead pictures.
2. Add the chrome families to `facts/picture_chrome.json` and one editor predicate with two structured reasons and style sentences.
3. Run focused checks, the twelve-day reel with before/after frames, and the two-seed byte guard; record evidence and the pixel-only cases.

## Progress
- 2026-11-30: KICKOFF/QUESTION exit; manager ruled 1a + 2a + 3a; base d9a94671; task opened.
- 2026-11-30: falsifiers red; rules, predicate and callers built; second QUESTION resolved (existing `lead_refused` reason, generalised validator). Focused tests 236 passed; front pins re-measured. Picture-only reel: 5 real + 1 nightly A4 frame change.
- 2026-11-30: lead-picture census found two legitimate URLs displaced by keeping a refused chrome lead; condition of Q2 not met. Exit QUESTION for a design delta before final EVIDENCE.

## Recall
### 2026-11-30T03:32:14+00:00 composition: RULE-006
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
| pending | pending | pending | pending |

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
- Keeping a source-chrome lead picture blocks promotion of two legitimate pictures (`dns-server-traffic.png`, a Bitly story image). Requires a ruling: revert the keep (and lose the editor's per-item picture reason on real days), or add a typed refused-picture field (ADR/schema).

## Terminal Status
- **Current state:** in progress on lane/eligibility
- **Next action:** write the failing falsifiers
- **PR:**
- **Merge commit:**

## Verification

``` bash
uv run pytest -q backend/tests/test_picture_facts_family.py backend/tests/test_curated_facts_source_chrome.py backend/tests/test_curated_longread.py backend/tests/test_curated_editor.py backend/tests/test_curated_order.py
uv run ruff check <changed files>
uv run pyrefly check backend/app/curated
```
