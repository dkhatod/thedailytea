---
id: TASK-DK0334
title: "the pin lives for one edition, and that is enforced"
owner: "Dhruv Khatod"
branch: ""
base: "7483415fbf93ad8bd9cf31716e82c58cb571e97b"        # HEAD sha at task creation; the gate diffs base..HEAD
status: ABANDONED
subproject: "composition"        # foundation | ingestion | composition | layout | onboarding
depends_on: []        # e.g. ["TASK-041"]
created: "2026-11-11"
updated: "2026-11-11"
---

## Goal

A pin is **this edition's exception**, and the code enforces that: it targets one edition, it survives a failed attempt, it is
consumed by a successful write, and it names what it pins — an item identity or a version, deliberately.

## Non-goals

The stance pin (`stance.owner-pin`): `voice.py` is the box agent's. Not the save-time shape of a
malformed pin (`TASK-DK0335`), beyond the typing this task needs to name an item and a version.

## Definition

- **Assumptions and readings:** two rulings. (1) A pin names the **item**: a story that updates is
  still the story the reader wanted, so the current version prints and `pin.version-newer {item,
  pinned, available}` states the change; no exact-version mode. (2) A pin is **consumed by the
  successful write**, in the transaction that writes the edition, and **survives a failed attempt**,
  because a failure is not a change of mind. Read "the transaction" as the session transaction
  `ComposeService.persist` runs on: `PinStore.spend` and `write_edition` on the same session, no
  commit between them.
- **Questions asked:** none needed; the owner ruled and warned about the two-transaction crash. One
  decision taken here and named: the spend goes **before** the insert, because the loser of a race
  must be refused by name and the edition number is not a lock either (two decides read the same
  `MAX(number)`).
- **Beyond the ask:** the pin's provenance is now honest — `at` is `"<number>@<date>"` from the
  attempt, not a string a setting carried — which is also what makes the two-attempt race statable
  in one field.
- **Raw material:** `ComposeService.persist` and `write_edition`; `next_edition_number`;
  `compose_intent._compose`; `pin.resolve`/`read_pin`; `ItemRef.item_id` versus `item_version_id`;
  `profiles.layout` jsonb.
- **Method and tools:** falsifiers at the real entry point against a database, plus a mutation of the
  consume. Two ceilings freed by splitting (`pin_refusals.py`, `pins.py`) rather than raising them.
- **Independent proof:** `SELECT layout ? 'pin'` before and after each attempt, and the stored
  `composer_plan` of each edition — the row, not the return value.
- **Rewritten ask:** make the pin live for one edition: bound to the attempt, spent by the write that
  commits it, kept by a failure, refused when another attempt spent it first, and recorded as drift
  when the story it named has a newer version.

**Falsifiers.**

1. **Today → success → tomorrow**: pin, compose, write; the next compose for the following edition **does not** carry the pin and
   leads with the material, with no refusal.
2. **Today → failure → retry**: a compose that fails leaves the pin intact, and the retry honours it.
3. **Version drift**: a pin naming a version whose item has a newer version **prints that version** and records
   `pin.version-newer {pinned, available}`; a pin naming the item prints the current one.
4. **Two attempts, one pin**: the second concurrent compose refuses by name; exactly one edition prints it.
5. **Mutation**: remove the consume-on-write and falsifier 1 goes red.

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

1. Read ADR-0086 and `pin.py`; decide the target shape with the owner (item vs version) — a one-line question if it is not
   already answered.
2. The binding: the attempt's identity, the consume-on-write transaction, the survive-on-failure path.
3. The five falsifiers, including the race.

## Progress
- 2026-11-11: **ruling 1 is code.** A pin names the **item**: `Pin` carries `version` (what the
  reader saw), `read_pin` no longer demands `at`, and `pin.resolve` answers which story of today's
  material a pin names and states `pin.version-newer {item, pinned, available}` when the pool holds
  a newer one. The current version prints. There is no exact-version mode.
- 2026-11-11: **ruling 2 is code, in one transaction.** `compose_intent` asks `header` before the
  plan and binds `at = "<number>@<local_date>"` to the attempt. `ComposeService.persist` spends the
  pin **first** and writes the edition second, on the same session: the loser of a race refuses with
  `PinSpent` before it reaches the insert (the edition number is not a lock either — two decides read
  the same `MAX(number)`), and a write that fails afterwards rolls the spend back. Crashes cannot
  split them: same transaction, no commit between.
- 2026-11-11: four falsifiers, all at the real entry point (a database): success spends and tomorrow
  has no pin; a failure keeps it; the race loses by name; drift prints the current version.
- 2026-11-11: two ceilings were freed by splitting, not by raising: `compose_intent.py` 728 -> 672
  (`services/pin_refusals.py` — the two refusal types and their payload), `repositories/profiles.py`
  185 -> 164 (`repositories/pins.py` — the pin's one statement with its transaction semantics).
- 2026-11-11: the register caught `pin.version-newer` with no row at the same gate as the banner.
  Added: row `exercised`, study `s2-vocabulary.md` row + `STUDY_ROWS` 139 -> 140, witness
  `test_a_pin_that_names_an_item_prints_the_version_the_pool_holds_and_states_the_drift`.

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
| A pin names the item; drift is a record, not a refusal. | `cd backend && uv run pytest -q tests/test_composition_pin.py -k version` | 2 passed: `pin.version-newer {item, pinned: a-v1, available: a-v2}`, lead prints `a-v2` | *must-print* drift is the same code path, not asserted separately |
| `at` is the compose attempt, not the setting. | `test_a_saved_pin_leads_the_paper_...` (setting says `hand-written`) and the DB test's `params["at"].startswith("1@")` | the record says `1@2026-11-11`: the composer's number and date | a re-compose after a failed attempt gets a new `at`; correct, and not asserted |
| A successful write spends the pin; tomorrow leads with the material. | `pytest -q tests/test_compose_pin_db.py -k spends` | 1 passed: `layout ? 'pin'` false after the write; the next edition's lead is not `pinned-by-owner` | a crash *between* the insert and the commit is not simulated; it is impossible by construction (one transaction) |
| A failed attempt keeps the pin. | `-k keeps` | 1 passed: refused with `PinUnsatisfied`, `layout ? 'pin'` still true | the retry that then succeeds is not asserted in that test |
| Two attempts, one pin: the loser refuses by name. | `-k loser` | 1 passed: `PinSpent`, `attempt` equals the loser's `at` | the winner's edit and the loser's rollback are asserted only by row counts |
| The consume is load-bearing. | mutation: `if False and composed.pin is not None` | 2 failed (spends, race), restored -> 4 passed | recorded manual run |
| `pin.version-newer` is registered because the paper can produce it. | `pytest -q tests/test_composition_vocabulary.py` + the study row | 8 passed: the row is `exercised`, the study and `STUDY_ROWS` agree at 140 | the witness is one shape (two versions, one item) |
| Every file stays inside its budget. | `python3 scripts/check_sizes.py` | 0 problems: `contract.py` 1236, `compose_intent.py` 672, `profiles.py` 164 | `profiles.py` sits exactly at 164: its next line must move a responsibility |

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
- none. Not asserted, named: a *must-print* item whose version drifts (same `pin.resolve` path); a
  crash between the insert and the commit (impossible: one transaction); and the API's 409 bodies for
  `pin_unsatisfied` / `pin_spent` (the types carry the status; the JSON is the API's to prove).

## Terminal Status
- **Current state:** both rulings are code; four falsifiers at the real entry point; the register row is in.
- **Next action:** `TASK-DK0335` (malformed pins fail at save).
- **PR:**
- **Merge commit:**

## Verification

``` bash
make verify-fast
```

## Abandoned
Abandoned 2026-11-15: expired composition direction; any code it left goes at plan step 9 (owner approved archiving; manager call on the reviewed-but-unmerged files).
