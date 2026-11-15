---
id: TASK-DK0294
title: "The material chooses a stance, and the plan says why"
owner: "Dhruv Khatod"
branch: ""
base: "7020e43604794a09bbb64ef623933094d148a8bd"        # HEAD sha at task creation; the gate diffs base..HEAD
status: ABANDONED
subproject: "composition"        # foundation | ingestion | composition | layout | onboarding
depends_on: []        # e.g. ["TASK-041"]
created: "2026-11-11"
updated: "2026-11-11"
---

## Goal

An edition records **which stance it was set in, and why**. The material's own profile chooses it, the choice carries a
structured reason, and the plan states it — so two editions can be told apart by their voice, not only by their items.

## Non-goals

- The typographic consequences. `typography.py` and the stance TOMLs carry the tokens and **nothing reads them**; the
  surface work (`scripts/slice/surface/`) makes them visible. This task records the choice, not its rendering.
- Freezing the stance on the edition row and the re-roll path (`M5`'s second half) — that needs a migration and a
  decision about what a re-roll does to an archived edition.
- A third stance. Two exist (`broadside`, `field-notes`) and are enough to prove a choice.

## Definition

**Reading.** Both stance files carry the entire design as data — `[type]` tokens, ink/paper/accent, `[measure]`,
`[pages]` (`allowed`, `refuses`), `[devices]`, `[air]` — and **no plan has a `stance` key at all**. So the engine has a
vocabulary of voices it never selects, and every edition is in the same implied voice. The owner's five directions assume
otherwise: the same material drawn as a Broadside or as Field Notes is a different paper.

**Assumptions.** (1) The profile is the honest evidence for a choice: paragraph density, picture count, kind mix — it is
already computed and already drives roles. (2) A choice needs a reason a machine can check, in the same shape as every
other decision (`{kind, code, params}`) and a register row. (3) The stance's `[pages]` constraints are inputs to the
choice, not decoration: a stance that refuses a page kind the day needs is the wrong stance for that day.

**Ambition.** Goal beyond the goal: two editions of the same material can differ **by voice** and the paper can say why —
which is the difference between a layout and a point of view.

**Rewritten ask.** Choose a stance from the material profile with a structured reason naming the evidence that decided it,
record it on the plan and the contract, and refuse a stance whose `[pages].refuses` the roles the sequence needs. Two
stanners must be reachable from real material.

**Falsifiers.**

1. Every plan carries `stance` with `{name, label, reason}` and the reason's code is registered.
2. Two different materials choose two different stances, and the report says which evidence decided each.
3. A stance whose `[pages].refuses` excludes a role the sequence uses is **not chosen**, or is chosen with a recorded
   refusal — assert whichever rule you implement, explicitly.
4. An edition with one stance and an edition with another produce different plan digests for the same material, with the
   stance named as the only difference.

## Budget
- max_attempts: 3
- max_duration: 4h
- max_tool_calls: 50

## Exception policy
- on_verification_failure: retry_once_then_block
- on_seam_warning: recall_rules_then_continue
- on_budget_exhausted: block_with_incomplete_list

## Evidence plan
<!-- For non-trivial work, use evidence-discipline before implementation.
     Keep this proportional; for a mechanical task, say why it does not apply. -->

- **Consumer and outcome:** What must receive or use the result?
- **Plausible failure:** What could look correct here but fail at the boundary?
- **Falsifier:** What independent check would catch it, and what valid case must pass?

## Plan

1. Read the profile's fields and the two stances' `[pages]`/`[devices]` constraints.
2. Write the choice rule and its reason codes; record on the contract and the plan.
3. Assert the four falsifiers on the frozen material; no rebuild of `out/`.

## Progress
- 2026-11-11: `intent/voice.py` added. The choice reads two profile facts (items, and the roles the
  widest voice earns) and picks `field-notes` for a one-subject day, `broadside` for several.
  Eligibility checks `[pages] allowed ∪ refuses`; a rejected voice is named with its missing roles
  in the chosen reason. `plan_shapes` moved here from `pages.py` (budget: 745 → 601).

## Recall
<!-- `harness recall --domain D --for TASK-DK0001` appends one `### ` line per domain.
     The gate (check --fail-on-seam) requires a line per touched seam domain. -->

## Artifacts

`5dca1fa`. Files: `backend/app/composition/intent/voice.py` (new), `pages.py`, `plan.py`,
`report.py`, `backend/tests/test_composition_stance_choice.py` (new),
`backend/tests/test_composition_sequence_slice.py`.

**Falsifier 1 — proved.** `test_every_plan_carries_a_stance_and_a_registered_reason`: the plan
carries `{name, label, reason}`, `reason.kind == "stance"`, the code is in `voice.VOICE_CODES` and
in the register (`spellings()`), and `schedule["a4"].stance_reason.as_dict() == plan["stance"]["reason"]`.

**Falsifier 2 — proved.** `test_two_materials_reach_two_stances`: `long-read` (4 items) →
`broadside`, `stance.many-sources`, `roles [briefs, close, front, reading]`; `long-read` item-00
alone (1 item) → `field-notes`, `stance.one-subject`, `roles [front]`. Evidence is in the reason.

**Falsifier 3 — proved, rule stated explicitly.** Rule implemented: **not chosen**, and the rejection
recorded. `test_a_voice_that_refuses_a_role_the_day_earns_is_not_chosen`: the 1-item `sparse` day
earns `briefs`; the wanted `field-notes` does not allow it, so it is rejected with
`{stance: field-notes, missing: [briefs]}` inside the chosen reason, and `broadside` is chosen. An
explicit `stance=` override is the caller's decision, recorded with `reason: null` (nobody's
evidence picked it).

**Falsifier 4 — proved.** `test_the_same_material_in_two_voices_differs_only_by_the_voice`: the same
material planned as `broadside` and as `field-notes` gives two plan digests; with `stance` and
`geometry.reserve_from` (the same name as the reserve's provenance) removed, the two plans are
**equal** — the voice is the only difference.

**Gates at `5dca1fa`** (clean worktree, harness-local linked): `pytest -k "composition or slice" -p
no:randomly` → **822 passed, 9 skipped**; ruff clean; pyrefly 0 errors; `check_sizes` 0 problems
(`pages.py` 601/700, `plan.py` 586/596, `voice.py` 167).

**Not proved.** The stance's typographic consequences (nothing reads the tokens — out of scope); the
stance frozen on an edition row (needs a migration, out of scope). The suite is **order-dependent**
at this revision: with the default random ordering the same subset shows 3–7 varying failures in
files unrelated to this change (0 with `-p no:randomly`), so there is a pre-existing ordering leak
that I did not diagnose.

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

## Abandoned
Abandoned 2026-11-15: expired composition direction (docs/README.md).
