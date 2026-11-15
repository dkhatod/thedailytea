---
id: TASK-DK0333
title: "a pin the paper cannot honour is a decision, not a fallback"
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

A pin the paper cannot honour is **visible and actionable at the compose boundary**. It is never swallowed by a silent legacy
fallback.

## Non-goals

The pin's lifetime and its consumption in the write transaction (`TASK-DK0334`), and the save-time
shape of a malformed pin (`TASK-DK0335`). Not the stance pin (`stance.owner-pin`): `voice.py` is the
box agent's. Not a "reader accepts the fallback" surface: falsifier 2 says one would have to record
its own distinct code, and nothing asks for that control today, so no control was invented.

## Definition

- **Assumptions and readings:** the refusal union is two things wearing one name. `IntentRefused`
  means *the engine cannot compose this*, and rung 2 answers it with the legacy paper on purpose.
  A pin is not that: it is the reader saying *this story must print*, so answering it with a paper
  that lacks the story is the silent omission the reasons discipline exists to stop. Read "by type"
  literally: `PinUnsatisfied` is **not** an `IntentRefused` and not a subclass of one, because the
  bug was one `except` catching both.
- **Questions asked:** none needed — the owner ruled on the two design questions and this task
  implements the first consequence. One thing I did **not** build: a control that lets a reader
  accept the fallback. Falsifier 2 allows one only if it records its own code, and nothing asks for
  it; a control nobody asked for is a setting with no perceivable default.
- **Beyond the ask:** the refusal carries **three** names, not two — the pin, the story by its
  title and source (not only its UUID), and what the material offered. A UUID is not actionable for
  the person who pinned it.
- **Raw material:** `compose_intent.decide` and `_compose`; `IntentRefused`; `pin.PinRefused`;
  the compose entry point `ComposeService.compose` → `decide` → `persist`; the DB suite's
  `test_failed_compose_writes_nothing` as the pattern for "nothing is written".
- **Method and tools:** the acceptance test goes through `ComposeService.compose` against a real
  database (a 400-block story, a must-print pin, `SELECT` on `editions` afterwards), and the engine
  direction through `compose_intent.decide` with a counted `legacy` callable. Mutation by hand:
  re-raise `IntentRefused("pin-refused")` and both tests go red.
- **Independent proof:** the database itself, not a fake: no row in `editions`, and the exception's
  message names the story — the two facts the reviewer asked for.
- **Rewritten ask:** make an unsatisfied pin a refusal at the compose boundary. No edition is
  written; the refusal names the story and the pin; an engine failure keeps its existing fallback.
  Prove both directions, and prove the branch is load-bearing by restoring the old catch.

**Falsifiers.**

1. **The acceptance test is at the real entry point**: compose with an impossible must-print pin → **no edition is written**, and
   the refusal carries the story's title and the pin's request. Checking only that `build_intent` raises does not count.
2. **A disclosed fallback is a choice, not a default**: if the path allows the reader to accept a fallback, the edition records
   that acceptance distinctly from an engine failure, and the two records are different codes.
3. **An engine failure still falls back** exactly as today (rung 2's behaviour unchanged) — both directions or the change breaks
   the flag.
4. **Mutation**: restore "catch `IntentRefused` → legacy" for `pin-refused` and falsifier 1 goes red.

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

1. Read `compose_intent.decide()` and the refusal union; separate *engine failure* from *pin unsatisfied* by type, not by string.
2. The refusal payload: title, pin, offered — structured plus human.
3. The acceptance test at the compose entry point, plus the engine-failure control.

## Progress
- 2026-11-11: `PinUnsatisfied(AppError)` (code `pin_unsatisfied`, 409) is raised by `_compose` from
  `PinRefused`; it does not derive from `IntentRefused`, so `decide`'s `except` cannot catch it. The
  exception carries `{pin, story, offered}` and its message reads as a sentence naming the story.
- 2026-11-11: `PinRefused` gained `story` (title and source beside the id) and `contract.py` builds
  the map once from the material's envelopes, so every refusal site states the story.
- 2026-11-11: acceptance at the real entry point, in a new slow file `tests/test_compose_pin_db.py`
  (the DB suite's own file is at its 1230-line budget): compose writes no edition, and the refusal
  names the title. Engine failure still falls back, proved with a counted `legacy` and a monkeypatched
  `build_intent`.
- 2026-11-11: mutation: re-raise `IntentRefused("pin-refused")` → both acceptance tests red;
  restored → green.

## Recall
### 2026-11-11T17:51:31+00:00 composition: RULE-006, INBOX, INBOX, INBOX, INBOX
<!-- `harness recall --domain D --for TASK-DK0001` appends one `### ` line per domain.
     The gate (check --fail-on-seam) requires a line per touched seam domain. -->

## Artifacts
- `backend/app/services/compose_intent.py` (`PinUnsatisfied`), `intent/pin.py` + `intent/contract.py`
  (the story in the refusal), `backend/tests/test_compose_pin_db.py`, `backend/tests/test_compose_intent.py`
- `docs/adr/0086-the-pin-is-this-paper.md` (consequences: `pin_unsatisfied`, no fallback)

## Claims
<!-- One row per claim. Every row needs a probe and a result. `not proved` is mandatory, even
     if it says "nothing beyond this row" - a claim without its negative is the defect this
     column exists to stop. `make audit-tasks` checks this file and every other.
     Legacy files still use the structured `- kind:` list below; both shapes are accepted. -->

| claim | probe | result | not proved |
|---|---|---|---|
| An unsatisfied pin writes no edition, at the real entry point. | `cd backend && uv run pytest -q tests/test_compose_pin_db.py` | 1 passed: `editions` is empty after `ComposeService.compose` raised, and the message names "The story the reader pinned" | the API's 409 body is not asserted; only the exception and the row count |
| The refusal and an engine failure are different types. | `test_the_two_refusal_types_are_disjoint` | `issubclass` false both ways; `code=pin_unsatisfied`, `http_status=409` | a future `except Exception` anywhere above could still catch both |
| An engine failure still falls back exactly as today. | `test_an_engine_failure_still_falls_back_and_records_why`; existing `test_a_plan_that_raises_falls_back_and_says_why` | `fell-back` / `plan-failed` on the edition, legacy paper returned | the fallback's own bytes are another file's claim |
| The branch is load-bearing. | mutation by hand: `raise IntentRefused("pin-refused", ...)` restored in `_compose` | 2 failed (`test_compose_intent`, `test_compose_pin_db`), restored -> 16 passed | the mutation is a recorded manual run, not a committed test |
| A reader can act on the refusal. | `refused.value.story` and `str(refused.value)` in both tests | `{"id", "title": "Story 1"/"The story the reader pinned", "source": "alpha"}` in the message | a title is only present when the material carries the story; an absent id says so |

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
- none. Not built, by choice: a reader-facing "accept the fallback" control (falsifier 2 permits one
  only with its own record code, and nothing asks for it).

## Terminal Status
- **Current state:** the pin's two refusals are separate types; no edition is written for an unsatisfied pin.
- **Next action:** `TASK-DK0334` (the pin's lifetime), then `TASK-DK0335` (malformed pins at save).
- **PR:** opened from this branch (`feat/composition-overhaul`).
- **Merge commit:** none yet.

## Verification

``` bash
make verify-fast
```

## Abandoned
Abandoned 2026-11-15: expired composition direction; any code it left goes at plan step 9 (owner approved archiving; manager call on the reviewed-but-unmerged files).
