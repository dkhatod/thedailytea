---
id: TASK-DK0548
title: "Investigate composition performance and visibility"
owner: "Dhruv Khatod"
branch: ""
base: "710ebc68680996a450ce4ba4e2459019c23af96e"        # HEAD sha at task creation; the gate diffs base..HEAD
status: IN_PROGRESS
subproject: ""        # foundation | ingestion | composition | layout | onboarding
depends_on: []        # e.g. ["TASK-041"]
created: "2026-12-04"
updated: "2026-12-04"
---

## Goal

Identify likely compose latency sources and recommend a measurable visibility strategy.

## Non-goals

Do not implement instrumentation or claim a hotspot without measurements.

## Definition

- **Assumptions and readings:** Treat speed as refresh through a readable edition, including ingestion and composition. Distinguish evidence from hypotheses.
- **Questions asked:** Owner chose first edition as the first baseline, with a warm repeat as comparison.
- **Beyond the ask:** Establish a repeatable latency baseline and regression guard without compromising quality or privacy.
- **Raw material:** Worker, ingestion, composition, logging and benchmark code.
- **Method and tools:** Trace call paths and timing boundaries and report uncertainty.
- **Independent proof:** Cite code and distinguish hypotheses from live measurements.
- **Rewritten ask:** Identify where a real edition spends time and recommend the smallest evidence-led route to faster editions.

## Budget
- Read-only investigation.

## Exception policy
- on_verification_failure: retry_once_then_block
- on_seam_warning: recall_rules_then_continue

## Evidence plan
- **Consumer and outcome:** The owner can select a measured performance investigation.
- **Plausible failure:** Historical comments or summed concurrent durations look like current bottleneck measurements.
- **Falsifier:** Trace current branches and timing boundaries; cite the missing live baseline.

## Plan
1. Trace job, fetch and composition paths.
2. Inspect existing timing coverage and limitations.
3. Recommend measurement and optimization priorities.

## Progress
- 2026-12-04: Inspected worker, refresh, ingestion, picture work and composition timing. No live run was measured.

## Recall
### 2026-12-04T17:49:28+00:00 composition: RULE-006, INBOX, INBOX, INBOX, INBOX
<!-- `harness recall --domain D --for TASK-DK0001` appends one `### ` line per domain.
     The gate (check --fail-on-seam) requires a line per touched seam domain. -->

## Artifacts
- Source investigation: `backend/app/worker.py`, `backend/app/services/refresh.py`, `backend/app/services/ingest_store.py`.

## Claims

| claim | probe | result | not proved |
|---|---|---|---|
| Worker logs one aggregate compose duration | `backend/app/worker.py:442-508` | Timer covers refresh and compose work. | Current stage latency or critical path. |
| Sources run concurrently on refresh | `backend/app/services/refresh.py:82-105` | One task per source. | Current network latency or production throughput. |
| Image work follows changed-item selection | `backend/app/services/ingest_store.py:77-102` | Header and decode passes precede insert. | Current image processing share. |

## Blockers
- No live timing baseline was captured; a representative first-edition baseline is needed before naming a bottleneck.

## Terminal Status
- **Current state:** Investigation reported; implementation not requested or approved.
- **Next action:** Design and capture a representative first-edition baseline.
- **PR:** none
- **Merge commit:** none

## Verification

- Read-only source inspection; no product files changed and no performance benchmark run.
