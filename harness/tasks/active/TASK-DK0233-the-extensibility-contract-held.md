---
id: TASK-DK0233
title: "The extensibility contract, held by tests"
owner: "Dhruv Khatod"
branch: ""
base: "978b534e0fdb719650af8004d6088acfd71949c8"        # HEAD sha at task creation; the gate diffs base..HEAD
status: NOT_STARTED
subproject: "composition"        # foundation | ingestion | composition | layout | onboarding
depends_on: []        # e.g. ["TASK-041"]
created: "2026-11-11"
updated: "2026-11-11"
---

## Goal

Every claim of the form *"to add X, nothing changes but Y"* becomes a test, so the engine stays extensible by
construction rather than by good intentions. Done means five tests exist and fail when the claim stops being true: a new
**voice** is one TOML and no Python; the stance's archetype registry and the code's archetype table name the same set; the
stance's device flags and `devices.py` name the same set; the plan schema version is **read** on load and an unreadable
version is refused by name; and a plan written before a field existed still loads or is refused with the version named.

## Non-goals

No new stance, no new archetype, no new device, no schema migration. This task adds the tests and the two small
code changes they require (reading the schema version, and a refusal). It does not touch `frontend/`, the reader, or the
slice's artifacts.

## Definition
<!-- Read .agents/skills/be-ambitious/SKILL.md before you fill this in: the seven
     fields below are its output plus the four rules in AGENTS.md "Before you
     start", not a form to guess at. Fill it before Plan and do not start work
     until every field is answered. A task without a Definition is a request, not
     a task. Routine work still gets one line per field, plus one sentence saying
     why it is routine. -->
- **Assumptions and readings:** "extensible, flexible, future-proof" is not a property a module has; it is a set of
  statements about *what you must change* to add something. I read the ask as "make those statements checkable", because
  a claim nobody tests is the class of defect this branch has spent a night deleting. Two readings existed: (a) a design
  document describing the seams, (b) tests that fail when a seam becomes a code path. I chose (b) and left the document
  as the map.
- **Questions asked:** none needed — the owner named the aim (modular, extensible, future-proof) and the plan already
  lists the four seams; the missing thing is enforcement, not direction.
- **Beyond the ask:** a professional would make the **registry** the source rather than a mirror — one table that both the
  loader and the code read, so a new archetype cannot exist in one place and be unknown in the other. That is the
  deeper fix; the tests below are what force it. If the two-table comparison shows the registry can be the only table,
  do that instead of the test.
- **Raw material:** `backend/app/composition/stance/stances.py` (`ARCHETYPES`, the device names, the docstring that says
  *"adding a stance is a file, not a code path"*), `stance/stance_file.py` (the loader), `intent/archetypes.py` (what each
  role requires), `intent/devices.py`, `intent/plan.py` (`"schema": 1`), `intent/contract.py`, and
  `docs/adr/0072-composition-architecture-draft.md` §2 (the versioned artifact).
- **Method and tools:** write each test against the current tree and let it fail where the claim is already broken; fix
  only what the test needs. The stance-file test writes its TOML **inside the test**, composes a small day, and asserts
  the sequence and the scale come from that file — no production TOML touched.
- **Independent proof:** the five tests themselves, each red before: (1) a synthetic stance composes with no code change;
  (2) `set(ARCHETYPES) == set(the archetype requirement table)`; (3) `set(stance device names) == set(devices.* public
  choosers)`; (4) a plan with `"schema": 99` is refused naming `99`; (5) a plan missing a field added after `schema: 1`
  loads with the field absent **or** is refused with the version named — never silently defaulted.
- **Rewritten ask:** "Turn the extensibility claims into five tests: a voice is a file, the archetype and device
  registries cannot drift from the code, and a plan's schema version is read and refused when unknown."

## Budget
- max_attempts: 3
- max_duration: 4h
- max_tool_calls: 50

## Exception policy
- on_verification_failure: retry_once_then_block
- on_seam_warning: recall_rules_then_continue
- on_budget_exhausted: block_with_incomplete_list

## Plan
1. Write the five tests against the current tree; record which fail and why (expect 1, 4 and 5 to fail, 2 and 3 to
   pass or fail depending on whether the sets already agree).
2. Read the schema version in whatever loads a plan and refuse an unknown one by name; keep `schema: 1` as the only
   writable value.
3. If a plan with a missing post-`1` field can only be defaulted, add the version bump path: a field added at `schema: 2`
   must not be required of a `schema: 1` plan.
4. If the archetype or device registries disagree, make the registry the only table rather than adding a comparison.
5. Run the composition suite and the register test; report both counts.


## Progress
- 2026-11-11: opened when the owner asked whether the aim is a production engine that is modular, extensible and future-proof. The plan now carries the claim table; this task makes the four cheapest claims checkable.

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

- **Merged:** `TASK-DK0249` (the plan's schema version) is this task's item 4, with the audit's shape for it:
  `plan.schema-unreadable` naming `{found, readable}` and `plan.schema-missing` for an artifact with no version.
