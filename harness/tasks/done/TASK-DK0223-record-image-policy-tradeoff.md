---
id: TASK-DK0223
title: "Record image-policy tradeoff"
owner: "Dhruv Khatod"
branch: ""
base: "34cfe47e937d7e3af32df6f3f92bb1db45cd038d"        # HEAD sha at task creation; the gate diffs base..HEAD
status: DONE
subproject: "docs"        # foundation | ingestion | composition | layout | onboarding
depends_on: []        # e.g. ["TASK-041"]
created: "2026-11-11"
updated: "2026-11-11"
---

## Goal

Record the owner-approved ADR statuses and the unnamed-divider tradeoff. Preserve historical decisions and distinguish acceptance from implementation.

## Non-goals

Do not change composition code, claim unverified behavior, or interfere with the manager's cache fix.

## Definition
<!-- Read .agents/skills/be-ambitious/SKILL.md before you fill this in: the seven
     fields below are its output plus the four rules in AGENTS.md "Before you
     start", not a form to guess at. Fill it before Plan and do not start work
     until every field is answered. A task without a Definition is a request, not
     a task. Routine work still gets one line per field, plus one sentence saying
     why it is routine. -->
- **Assumptions and readings:** The owner accepts the discussed ADRs, including the promotion and non-consuming-device amendments. Acceptance is not proof of implementation.
- **Questions asked:** The owner confirmed acceptance twice and delegated the reconciliation choice.
- **Beyond the ask:** Preserve the actual historical proposal while making the current policy and its visual tradeoff explicit.
- **Raw material:** ADRs 0072 and 0075 and amendments, current git history, and the reported landed image pass.
- **Method and tools:** Check current statuses and concurrent changes, then update narrow status and consequence text.
- **Independent proof:** Documentation verification gate and diff check.
- **Rewritten ask:** Record acceptance and the cost of conservative divider classification, without changing code or overstating proof.

## Budget
- max_attempts: 3
- max_duration: 4h
- max_tool_calls: 50

## Exception policy
- on_verification_failure: retry_once_then_block
- on_seam_warning: recall_rules_then_continue
- on_budget_exhausted: block_with_incomplete_list

## Plan
1. Check the current history and accepted policies.
2. Update statuses and document the tradeoff.
3. Verify docs and record evidence.

## Progress
- 2026-11-11: Recorded owner acceptance of the two ADR-0072 amendments and the unnamed-divider tradeoff. The manager already marked ADR-0075 amendment 02 historical. Reproduced a separate identity-normalization collision and reported it as an implementation blocker.

## Recall
### 2026-11-11T00:09:07+00:00 composition: RULE-006, INBOX, INBOX, INBOX, INBOX
<!-- `harness recall --domain D --for TASK-DK0001` appends one `### ` line per domain.
     The gate (check --fail-on-seam) requires a line per touched seam domain. -->

## Artifacts
- `docs/adr/0072-amendment-01-vocabulary.md`, `docs/adr/0072-amendment-02-justified-image-promotion.md`, `docs/adr/0072-amendment-03-non-consuming-devices.md`, `docs/adr/0075-amendment-03-image-repeats.md`

## Claims
<!-- One row per claim. Every row needs a probe and a result. `not proved` is mandatory, even
     if it says "nothing beyond this row" - a claim without its negative is the defect this
     column exists to stop. `make audit-tasks` checks this file and every other.
     Legacy files still use the structured `- kind:` list below; both shapes are accepted. -->

| claim | probe | result | not proved |
|---|---|---|---|
| The documentation gate accepts the ADR updates. | `make verify-docs` | seam gate and scrub passed; harness tests passed | Image and pointer implementations |
| Unknown-provider URL normalization can collapse distinct URLs. | `backend/app/composition/intent/identity.py` `identity_of` with `https://example.invalid/image?w=cat` and `?w=dog` | Both return the same certain identity | Whether either URL resolves to a different image in a real source |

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
- Image suppression must not be declared fully conformant while unknown-provider normalization may collapse distinct URLs. This is outside the documentation change and is reported for a separate implementation fix.

## Terminal Status
- **Current state:** ADR status and tradeoff documented; separate identity defect reported.
- **Next action:** Manager fixes unknown-provider normalization and verifies the cache derivation guard.
- **PR:** not requested
- **Merge commit:** not applicable

## Verification

``` bash
make verify-docs
```
- **PR:** https://github.com/dkhatod/thedailytea/pull/101
