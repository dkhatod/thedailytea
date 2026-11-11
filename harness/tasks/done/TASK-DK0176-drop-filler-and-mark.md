---
id: TASK-DK0176
title: "Drop filler, and mark holdovers as a design note"
owner: "Dhruv Khatod"
branch: ""
base: "a86f91b"        # HEAD sha at task creation; the gate diffs base..HEAD
status: DONE
subproject: "composition"
depends_on: []        # ADR-0060; follows the settings audit in TASK-DK0175
created: "2026-11-08"
updated: "2026-11-11"
---

## Goal

Two capabilities that were designed, never built, and still promised on the
settings surface are retired in the documents: **filler** (whole units and
pull-quotes closing the bottom of a page) is dropped, and **holdovers** stay a
written-down design note with no task behind it — while ADR-0059's archive fill
stands as what answers the slow-day case.

## Non-goals

- Any code change. No reason code is removed, no stage is added or deleted, and
  `edition_items.role` keeps `filler`/`pull_quote` (ADR-0060 §4: a migration
  against a `spec`-tier schema for an enum value no code writes).
- Deleting the rejected design. §5 and §6 stay as the record of what was
  considered and why it lost.
- Touching `docs/page-contract.md`'s pull-quote type rule, which follows the role
  value that still validates.

## Definition
- **Assumptions and readings:** Reading: two promised capabilities never existed, and the documents, not the code, are wrong. Interpretations seen: (a) build filler, (b) remove it from the documents, (c) leave the promise. Chose (b): ADR-0059's archive fill is what answers the slow day, and a second mechanism with no task behind it is a promise we cannot keep.
- **Questions asked:** Asked the owner: drop filler or keep it as a written note — answer: drop filler, keep holdovers as a note with no task behind them. That answer is what the documents now say.
- **Beyond the ask:** a top engineer states *why* each was dropped, not just that
  it was, so the next person does not rediscover the same ground — filler's every
  mitigation was a rule about not looking manufactured, and holdovers would cost
  a write-path seam plus an admission rule that runs before the window filter.
  And they mark the withdrawn task ids in the programme table, because a roadmap
  that lists a dead task is the same defect one level up.
- **Raw material:** `composer-extensibility.md` §5, §6, §9, §10, §12 (the
  capability roadmap and the surface it promised); `composer-design.md` §6 (the
  pool table), §10 (the soft bottom), §15 (reason codes), §17–§19 (tests, open
  questions, slices); ADR-0041 (the original decision); `docs/decisions.md`.
- **Method and tools:** amend rather than delete — a banner, a corrected claim,
  and a struck task row; one ADR (ADR-0060) that records the decision and
  amends ADR-0041's status line.
- **Independent proof:** `make verify-docs` (seam gate, scrub, harness tests);
  the source-of-truth rule holds — `composer-extensibility.md` owns the
  roadmap, `composer-design.md` owns the design, ADR-0060 owns the decision, and
  no fact is stated twice with different words.
- **Rewritten ask:** "Retire filler and demote holdovers in the documents, with
  one ADR that says why and what each would cost, and no code change."

## Budget
- max_attempts: 3
- max_duration: 1h
- max_tool_calls: 60

## Exception policy
- on_verification_failure: retry_once_then_block
- on_seam_warning: recall_rules_then_continue
- on_budget_exhausted: block_with_incomplete_list

## Plan
1. ADR-0060: the decision, the cost of each capability, the schema note, the
   alternatives.
2. ADR-0041: status line marks the withdrawn decisions.
3. `composer-extensibility.md`: header, §5/§6 titles and banners, §9 wording,
   §10 programme table (DK0100/DK0101 withdrawn), §12 risks.
4. `composer-design.md`: header, the Filler pool row, the Filler passage (which
   also claimed a 30-day archive bound the surface never promised), §10 title and
   banner, §15 reason rows, §17 test names, §18 open questions, §19 slices.
5. `docs/ARCHITECTURE.md` principle 4 and `docs/decisions.md` #23.

## Progress
- 2026-11-08: the audit in TASK-DK0175 found §9 listing two paper-level toggles
  that did nothing. The owner chose to drop filler and keep holdovers as a note.
- 2026-11-08: `composer-design.md` §6 claimed the archive reaches "up to 30 days".
  The surface promised "older than your look-back", and ADR-0059 followed the
  surface, so that sentence is corrected rather than left as a second rule.
- 2026-11-08: `make verify-docs` green (seam gate passed, scrub clean, 102 harness
  tests).

## Recall
### 2026-11-08T00:00:00+00:00 composition: ADR-0041, ADR-0059

## Artifacts
- ADR: `docs/adr/0060-no-filler-and-holdovers-stay-a-design-note.md` (accepted)
- Docs: `composer-extensibility.md` §5/§6/§9/§10/§12, `composer-design.md`
  §6/§10/§15/§17/§18/§19, `ARCHITECTURE.md` §4, `decisions.md` #23

## Claims
- kind: command_ran
  command: make verify-docs
  result: pass (seam gate passed, scrub clean, 102 harness tests passed)
- kind: criterion_met
  criterion: no document promises filler or holdovers as work in flight
  evidence: §5 and §6 retitled with banners; §10 programme row withdrawn; §12 risk
    rows state not-applicable/dropped; composer-design §19 slice 6 struck
- kind: criterion_met
  criterion: no code, schema or reason vocabulary changes
  evidence: the diff touches docs only; the `filler`/`pull_quote` role values stay
    (ADR-0060 §4)

## Blockers
- none

## Terminal Status
- **Current state:** work complete, awaiting review
- **Next action:** review; ADR-0060 is accepted, so this can merge with the docs.
- **PR:**
- **Merge commit:**

## Verification

``` bash
make verify-docs
```
- **PR:** https://github.com/dkhatod/thedailytea/pull/101
