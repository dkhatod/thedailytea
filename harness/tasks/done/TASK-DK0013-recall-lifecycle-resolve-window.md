---
id: TASK-DK0013
title: "Recall lifecycle: resolve, window, validation, expiring-soon digest"
owner: "Dhruv Khatod"
branch: "feat/harness-recall-lifecycle"
base: "09526c13bddb8a77c753f81b4fca528eb5436c09"        # HEAD sha at task creation; the gate diffs base..HEAD
status: DONE
subproject: "harness"        # foundation | ingestion | composition | layout | onboarding
depends_on: []        # e.g. ["TASK-041"]
created: "2026-10-17"
updated: "2026-10-17"
---

## Goal

Inbox entries have an explicit lifecycle: they leave the recall and promotion
pools when promoted, resolved, or expired (window configurable, default 30
days). `capture` validates `--domain` against the toml vocabulary and warns on
unrecognised task ids; the digest surfaces entries about to age out. `tooling`
is an official domain.

## Non-goals

No deletion of historical inbox entries (curation is promote/resolve, never
purge). No migration of the 10 domain-drifted historical entries. No
enforcement of Definition in the `task update` gate (prose sections stay an
AGENTS.md mandate). TASK-DK0012 is not retrofitted.

## Definition
- **Beyond the ask:** the requester asked to widen the recall window and clean
  the old inbox. The deeper fix is an explicit lifecycle: `resolve` removes
  handled entries immediately (the real answer to "resolved issues still
  present after a harness update"), write-time validation stops the next
  vocabulary change from silently stranding data, the digest's "Expiring
  soon" section lets the weekly promotion act before the cliff, and curation
  dogfoods resolve instead of deleting rows. Also: task files must be defined
  (five-point Definition), not just logged.
- **Raw material:** the 40 real entries in `harness-local/inbox/*.jsonl` (10/40
  domain drift, the `issue:dead-link` ×2 pair in 2026-10-14.jsonl, legacy
  refs `TASK-002`/`PLAN-foundation`); `harness/harness.toml [domains]` as the
  contract; the existing `_iter_inbox`/`_candidates`/`_occurrence_stats` code;
  AGENTS.md memory protocol + harness/README.md command contract.
- **Method and tools:** TDD (`harness/tests/test_lifecycle.py` red → green,
  subprocess CLI tests with the `harness_repo` fixture), `make verify-fast`/
  `verify-full`, live smoke of recall/promote/digest/resolve against the real
  inbox, before/after digest output as evidence.
- **Independent proof:** `make verify-fast` + `verify-full` in CI; the
  `harness task update` verification gate; a reviewer can re-run
  `harness digest` and `promote list` and see the lifecycle behave; curation
  decisions are diffable in `harness-local/stats/resolved.jsonl` (reversible).
- **Rewritten ask:** give the inbox an explicit lifecycle — entries leave the
  recall pool when promoted, resolved, or aged out (window configurable,
  default 30); validate `--domain` on capture and recall against the toml
  vocabulary and warn on unrecognised task ids; surface about-to-expire
  candidates in the digest; add `tooling` as a domain; require agents to
define task files via a five-point Definition (template + AGENTS.md);
curate the old inbox by resolving stale entries and retagging the dead-link
pair — never deleting; prove it with lifecycle tests and a live curation run.

## Budget
- max_attempts: 3
- max_duration: 4h
- max_tool_calls: 50

## Exception policy
- on_verification_failure: retry_once_then_block
- on_seam_warning: recall_rules_then_continue
- on_budget_exhausted: block_with_incomplete_list

## Plan
1.
2.
3.

## Progress
- 2026-10-17: 8 lifecycle tests red → green (resolve, window config, capture
  validation, expiring-soon digest). Fixed digest bug: expiring-soon read the
  7-day digest window instead of the 30-day recall window. Added `tooling`
  domain + `recall_window_days` to toml; Definition section in both task
  templates; AGENTS.md mandate; README command contract updated.
- 2026-10-17: curated the old inbox without deleting: resolved the 2
  superseded tooling entries (task-ID max-scan, missing .py suffix — both
  fixed in 6932a43), retagged the `issue:dead-link` pair so the false ×2
  recurrence is gone from the digest. Task review: 20/20 done tasks at
  READY_FOR_REVIEW, only this task active — nothing to move.

## Recall
<!-- `harness recall --domain D --for TASK-DK0001` appends one `### ` line per domain.
     The gate (check --fail-on-seam) requires a line per touched seam domain. -->

## Artifacts
- <PR URL, migration files, ADR links>

## Claims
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

## Claims
- kind: command_ran
  command: uv run pytest harness/tests/ -q
  result: pass (44 passed)
- kind: command_ran
  command: make verify-fast
  result: pass
- kind: criterion_met
  criterion: resolved entries leave the recall and promotion pools immediately
  evidence: "resolve TASK-0006@2026-10-09T17:54:04" then recall shows 0 matches
- kind: criterion_met
  criterion: task files are defined via the five-point Definition
  evidence: harness/tasks/TEMPLATE.md + AGENTS.md Task lifecycle + this file's Definition

## Blockers
- none

## Terminal Status
- **Current state:** implementation complete, tests green, verify-fast green
- **Next action:** user reviews; then READY_FOR_REVIEW (gate re-runs verify-fast)
- **PR:** https://github.com/dkhatod/thedailytea/pull/46
- **Merge commit:**

## Verification

``` bash
make verify-fast
```
- **PR:** https://github.com/dkhatod/thedailytea/pull/101
