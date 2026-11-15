---
id: TASK-DK0220
title: "T3 smallest targeted change against the top limitation"
owner: "Dhruv Khatod"
branch: ""
base: "0b2e37435ea798a3bb6109960cf21ea107d63bac"        # HEAD sha at task creation; the gate diffs base..HEAD
status: ABANDONED
subproject: "composition"        # foundation | ingestion | composition | layout | onboarding
depends_on: []        # e.g. ["TASK-041"]
created: "2026-11-10"
updated: "2026-11-10"
---

## Goal

T3: attempt the smallest change that could remove the top limitation. Handoff: `docs/handoffs/T3-targeted-change.md`. This task exists so the overhaul is decided by
evidence rather than by momentum; it produces an artifact and a report, not a redesign.

## Non-goals

No new modules. No storage change. No reader change. No deletion of working code. For T0–T2,
no code change at all.

## Before you start

Read, in this order: `AGENTS.md`; `docs/paper-task-plan.md`; `docs/handoffs/T3-targeted-change.md`; then the documents
that handoff names. Use `.agents/skills/be-ambitious/SKILL.md` and answer its four questions in
the Plan. Practice abstract thinking in three lines: the abstraction, the invariant it
implies, and one observation that would falsify it. For visual output, also read
`.agents/skills/blank-page/SKILL.md` and use `docs/handoffs/visual-review.md`.

## Definition

- **Reading of the ask.** T3 — attempt the smallest change that could remove the top limitation. The task is not to improve the composer; it is to
  produce the evidence the next decision needs, at the standard set in
  `docs/paper-task-plan.md`.
- **Assumptions.** The frozen inputs and the real reader are reachable; the current composer
  is the baseline until ADR-0072 says otherwise; nothing in this task changes what a reader
  sees.
- **Questions asked.** The handoff lists the three genuine ambiguities and a recommended
  answer for each. The implementer asks only those, and only if the docs do not answer them.
- **Ambitious reading.** Altitude: a defensible answer to whether the paper we have can become the paper we want. Depth: prove it with an outside judge, not with an
  opinion. Range: borrow the method of a field that already solves provenance (archival
  science) rather than its vocabulary.
- **Rewritten ask.** Hand `docs/handoffs/T3-targeted-change.md` to one implementer agent, together with the frozen input
  and a branch. It files the report the handoff asks for; the manager checks the evidence and
  the owner reviews anything visual.

## Claims

<fill when done>

## Artifacts

<fill when done>

## Blockers

<fill when done>

## Terminal Status

NOT_STARTED

## Abandoned
Abandoned 2026-11-15: expired composition direction (docs/README.md).
