---
id: TASK-DK0362
title: "Trace intent curation to reader"
owner: "Dhruv Khatod"
branch: ""
base: "b9868883d88f80470c7d726f885ebb8950db98c1"        # HEAD sha at task creation; the gate diffs base..HEAD
status: IN_PROGRESS
subproject: ""        # foundation | ingestion | composition | layout | onboarding
depends_on: []        # e.g. ["TASK-041"]
created: "2026-11-13"
updated: "2026-11-13"
---

## Goal

Trace a reproducible mixed-day intent sequence through pagination and the reader's reported figure overflow. Identify the smallest evidence-backed next implementation slice and its acceptance checks.

## Non-goals

Do not change ranking policy, production behavior, archive contracts, settings, or the reader design during investigation. Do not replace the intent or legacy engine.

## Definition
<!-- Read .agents/skills/be-ambitious/SKILL.md before you fill this in: the seven
     fields below are its output plus the four rules in AGENTS.md "Before you
     start", not a form to guess at. Fill it before Plan and do not start work
     until every field is answered. A task without a Definition is a request, not
     a task. Routine work still gets one line per field, plus one sentence saying
     why it is routine. -->
- **Assumptions and readings:** Build on intent, with legacy as a comparison and fallback. Investigate both composer and real-reader boundaries before proposing changes.
- **Questions asked:** The owner approved the mixed-day milestone and two parallel lanes. When a page role cannot take the next item, the owner chose to explore reordering. Constraints and structured reasons remain to be designed and approved.
- **Beyond the ask:** Connect curated editorial decisions to complete, correctly rendered content and a reviewable edition.
- **Raw material:** Intent source and mixed-day inputs, stored and fresh plan hashes, actual reader geometry, north star, and applicable ADRs.
- **Method and tools:** Use two bounded independent scouts, isolated artifacts and browser ports, explicit controls, and manager review.
- **Independent proof:** Reproduce plan-to-page membership and reader box geometry from named inputs; use controls and record what each probe cannot establish.
- **Rewritten ask:** Trace the smallest credible path from intent curation to an honest, readable paper, and propose the next reversible implementation slice.

## Budget
- Use at most two concurrent Dirk scouts. Keep each lane read-only except for isolated private evidence. The manager reviews before implementation.

## Exception policy
- on_verification_failure: retry_once_then_block
- on_seam_warning: recall_rules_then_continue

## Evidence plan
<!-- For non-trivial work, use evidence-discipline before implementation.
     Keep this proportional; for a mechanical task, say why it does not apply. -->

- **Consumer and outcome:** The reader receives ordered, complete material and faithful composition from the actual intent plan.
- **Plausible failure:** A planned shared page can become separate pages; a planned fit can overflow in the reader.
- **Falsifier:** Compare named input membership and placements across stages; measure the actual sheet and verify a valid non-overflow control.

## Plan
1. Recall composition and layout evidence and dispatch two read-only lanes.
2. Review findings and independently check the highest-risk claims.
3. Record the outcome and obtain alignment before any consequential implementation.

## Progress
- 2026-11-13: Owner approved intent-led mixed-day milestone and two parallel investigations. Both scouts completed and saved private probes. Manager independently reran the mixed-day estimate probe at `dd9c10d3`: three items are planned as one briefs page but no briefs page is emitted; five items are held. The probe process exits 0 while the underlying driver reports exit 1 for phone-ledger findings. No rendered mixed-day output was verified.
- The reader scout measured a later full-width figure crossing the clipped sheet in old and fresh plans; it traces separate planner pool-accounting and continuation-image adapter risks. Manager has not independently rerun that browser trace. Deep-page painted pixels remain inconclusive.
- Both scouts reported developer friction; the intent scout also reviewed the manager brief. User approved improving briefs, current handoff, probe reuse and proportional scouting.

## Recall
### 2026-11-13T16:00:24+00:00 layout: INBOX, INBOX, INBOX, INBOX, INBOX
### 2026-11-13T16:00:24+00:00 composition: RULE-006, INBOX, INBOX, INBOX, INBOX
<!-- `harness recall --domain D --for TASK-DK0001` appends one `### ` line per domain.
     The gate (check --fail-on-seam) requires a line per touched seam domain. -->

## Artifacts
- Existing reader evidence: `harness-local/agent-workflow/evidence/dk0360-reader-fit/README.md`.
- New reader trace: `harness-local/agent-workflow/evidence/dk0362-figure/README.md`.
- Reproducible intent estimate: `harness-local/agent-workflow/evidence/dk0362-intent/README.md` and `probe.py`.

## Claims
<!-- One row per claim. Every row needs a probe and a result. `not proved` is mandatory, even
     if it says "nothing beyond this row" - a claim without its negative is the defect this
     column exists to stop. `make audit-tasks` checks this file and every other.
     Legacy files still use the structured `- kind:` list below; both shapes are accepted. -->

| claim | probe | result | not proved |
|---|---|---|---|
| The named mixed-day estimate plans three briefs together but emits no briefs page and holds five items. | `PYTHONSAFEPATH=1 uv run python harness-local/agent-workflow/evidence/dk0362-intent/probe.py` | Manager reproduced both signatures; driver reported exit 1. | Not a measured pass, browser rendering, or evidence of desired policy. |
| The figure geometry crosses the dev-reader sheet edge. | `harness-local/agent-workflow/evidence/dk0362-figure/README.md` | Scout reports a 196.7px crossing and an inflate/restore control. | Manager has not rerun the browser; deep-page painted pixels and production remain unproved. |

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
- The owner chose to explore reordering; exact ordering constraints, structured reasons, and shared-page semantics need alignment before changing the contract.
- The estimate driver's phone ledger reports blocking findings; reproduce and scope separately before claiming a product phone defect.
- Existing full verification has not passed on the checkpoint.

## Terminal Status
- **Current state:** Investigations reported; intent estimate independently reproduced. Figure browser result awaits independent review.
- **Next action:** Design bounded reordering constraints and shared-page behavior for owner review; specify falsifiable implementation slices and keep fit accounting separate.
- **PR:** None.
- **Merge commit:** None.

## Verification

``` bash
make verify-fast
```
