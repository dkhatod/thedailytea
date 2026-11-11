---
id: TASK-DK0012
title: "Track usage of inbox captures for promotion significance"
owner: "Dhruv Khatod"
branch: "feat/harness-usage-tracking"
base: "532bffa9cec37cc101fce3010a666044dc34b173"        # HEAD sha at task creation; the gate diffs base..HEAD
status: DONE
subproject: ""        # foundation | ingestion | composition | layout | onboarding
depends_on: []        # e.g. ["TASK-041"]
created: "2026-10-17"
updated: "2026-10-17"
---

## Goal

Count how often an inbox capture is surfaced (recall imprints) and actually
applied (`harness use`), and surface both in `promote list` and
`promotion_evidence`, so promotion is evidence-based: applied knowledge
outranks merely recurring issues.

## Non-goals

- No rule-level (post-promotion) usage tracking.
- No change to the scoring of `recall` itself.

## Budget
- max_attempts: 3
- max_duration: 4h
- max_tool_calls: 50

## Exception policy
- on_verification_failure: retry_once_then_block
- on_seam_warning: recall_rules_then_continue
- on_budget_exhausted: block_with_incomplete_list

## Plan
1. TDD: harness/tests/test_usage.py (red).
2. usage.jsonl under harness-local/stats; recall imprints returned candidates.
3. `harness use <key>` validates against the inbox, records application.
4. promote list shows/ sorts uses; accept stores recalls+uses in evidence.
5. Docs: README command contract, AGENTS.md memory protocol.
6. Note: three pre-existing shell=True subprocess sinks (gate/corpus) fixed
   with shlex.split as the lint gate required; behavior-identical for the
   simple command strings in harness.toml/rules/corpus.
3.

## Progress
- Branch feat/harness-usage-tracking from 532bffa; task TASK-DK0012.
- TDD: harness/tests/test_usage.py (6 tests, red first).
- harness-local/stats/usage.jsonl: recall imprints returned candidates;
  `harness use <key>` validates against the inbox and records application.
- promote list shows rec/recalls/uses, sorts uses first; accept stores
  recalls+uses in promotion_evidence.
- Docs: harness/README.md command contract, AGENTS.md memory protocol.
- Also (lint-gated): three pre-existing shell=True subprocess sinks
  (verify gate, corpus sensors/run) now shlex.split without a shell;
  behavior-identical for the simple command strings in the configs.
- <date>: <what happened, what was decided>

## Recall
<!-- `harness recall --domain D --for TASK-DK0001` appends one `### ` line per domain.
     The gate (check --fail-on-seam) requires a line per touched seam domain. -->

## Artifacts
- <PR URL, migration files, ADR links>

## Claims
- 36 harness tests pass (30 pre-existing + 6 new).
- make verify-fast green.
- Live smoke: recall imprints, use validates + counts, promote list
  sorts the used candidate above x2-occurrence candidates, accept
  stores evidence.
- Local-only stats: harness-local/stats/ is gitignored with the rest of
  harness-local/, so no usage data leaves this machine.
<!-- Structured, verifiable assertions. Fill in at terminal status.
     Kinds: command_ran | file_exists | gate_passed | criterion_met -->
- kind: command_ran
  command: make verify-fast
  result: pass
- kind: file_exists
  path: backend/app/plugins/rss.py
- kind: criterion_met
  criterion: <text from Goal>
  evidence: <link or command output>

## Blockers
- none

## Terminal Status
- **Current state:**
- **Next action:**
- **PR:** https://github.com/dkhatod/thedailytea/pull/46
- **Merge commit:**

## Verification

``` bash
make verify-fast
```
- **PR:** https://github.com/dkhatod/thedailytea/pull/101
