---
id: TASK-DK0326
title: "the pin: this paper, decided by the owner and remembered"
owner: "Dhruv Khatod"
branch: ""
base: "5001e125f7985ce0bd4a9054e167b7423095b16d"        # HEAD sha at task creation; the gate diffs base..HEAD
status: ABANDONED
subproject: "composition"        # foundation | ingestion | composition | layout | onboarding
depends_on: []        # e.g. ["TASK-041"]
created: "2026-11-11"
updated: "2026-11-11"
---

## Goal

One edition's exception, decided by the owner and remembered: **which story leads, and which stories must print**. Recorded as
`pinned-by-owner {what, value, at}`, honoured by the sequence, and **refused with both names** when it cannot be.

## Non-goals

The stance override (`voice.py`, `stance.owner-pin`): another agent owns `voice.py` this turn, so an
owner's stance pin stays a follow-up. No UI and no media: the pin decides which story leads and which
stories must print, and nothing else. Not the write path for the setting (`services/layouts.py`
refuses an unknown key; accepting `pin` costs that validator a split).

## Definition

- **Assumptions and readings:** A setting is a rule for every edition; a pin is *this* edition's
  exception, remembered so an archive re-renders the same paper (the owner's words, approved in
  `TASK-DK0301` §The pin). The record is `{kind: "owner", code: "pinned-by-owner", params: {what,
  value, at}}`. A sequence may not override a pin. A pin that cannot be honoured refuses with both
  names instead of falling back. The pin is never inferred: an absent pin records nothing. Read "the
  plan" as the contract plus `surface_plan`, and "the edition" as the identity string the owner
  wrote — the number does not exist when the plan is built, so `at` carries the owner's name for it.
- **Questions asked:** none needed from the owner — the design was approved verbatim today. Two
  questions went to `harness-local/questions.md` instead, because a non-interactive run must choose:
  (1) where `at` comes from (recommendation taken: the owner's own name for the edition, copied into
  the record, because the edition number is assigned after the plan is built); (2) whether the
  setting's write path belongs in this turn (taken: no — `services/layouts.py` refuses the key and
  accepting it costs that validator a split, so the composer reads `profile.layout["pin"]` and the
  write path is the follow-up).
- **Beyond the ask:** the reasons discipline asks for a record, and a record nobody can act on is
  prose. So the pin also *orders* the edition — a must-print story is reserved before the material
  fills — because a story placed last gets what is left, which is the same defect as holding it. And
  the refusal carries both names as data (`{pin, offered}`), so the composer reports
  `pin-refused` instead of a generic `plan-failed`.
- **Raw material:** `TASK-DK0301` §The pin; the owner's decision, verbatim; ADR-0071 §3;
  `backend/app/composition/intent/contract.py::build_intent` (lead, `ranked`, `held`);
  `intent/pages.py::PageSequence.opening_item`; `_goldens.py` and
  `tests/test_composition_lead.py::NO_SEQUENCE` (the whole-record digests).
- **Method and tools:** falsifier-first: one test per falsifier, written before the mechanism could
  satisfy it, including the **no-pin** direction, because a pin that always wins passes "the pin
  wins". Evidence by isolation: `git worktree` at HEAD with only this task's files copied in, to
  attribute every failure to the writer who caused it; digests of two independent inputs for the
  inert case; `python3 scripts/check_sizes.py` for the ceiling.
- **Independent proof:** the real paginator, not a mock: a 400-block story refuses, a must-print
  story takes the room another story had, and the same material built at HEAD and here hashes to
  `6ab09d5c094178e3` in both trees. The owner's round/probe is the outside judge for the drawn page.
- **Rewritten ask:** a profile setting carries one edition's pin — **which story leads** and
  **which stories must print**. It reaches the contract, outranks the sequence, records
  `pinned-by-owner {what, value, at}` on the field it decided, and a plan that cannot honour it
  refuses naming both. The reader sees the result; the archive replays it.

**Falsifiers.**

1. **Pinned lead leads**: a pin naming a story that fits opens the front with it, and the plan records
   `pinned-by-owner {what: "lead", value: <item>, at: <edition>}` on the lead decision.
2. **The sequence may not override it — proved both ways**: a run whose material choice differs still leads with the pin, and a
   run with no pin leads with the material's. A pin that always wins is not a pin.
3. **A pin that cannot be honoured refuses with both names**: a pinned story needing more pages than the budget refuses,
   naming the pin and the material's alternative; it does not silently hold the story.
4. **A must-print pin prints or refuses**: the story is present with a page range, or the plan refuses.
5. **No pin, no record**: an edition with no pin carries no `pinned-by-owner`, and its digest is unchanged — the inert case.
6. **The archive replays it**: `at` lets a re-render reproduce the pinned lead from the frozen plan without reading the
   setting again.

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

1. The setting and its shape (read `TASK-DK0301` §The pin first). **Done**: `intent/pin.py` holds
   `Pin {lead, must_print, at}`, `read_pin(settings)`, `PinRefused` and the record builder.
2. The constraint into the contract, the sequence honouring it, the record on the decided field.
   **Done**: `build_intent(..., pin=...)`; the pin outranks the sequence and the displaced answer is
   in `Lead.overridden`; the lead's record is `Lead.reason`, a must-print story's is `pages[].pins`
   on the page that prints it. `intent/lead.py` was extracted (the lead record), and
   `intent/media_art.py` too, so `contract.py` stays under its 1239 ceiling (now 1231).
3. The refusal, both names in the message. **Done**: `PinRefused.params` carries
   `{pin, offered}`; the composer reports it as `pin-refused`, not `plan-failed`.
4. The six falsifiers, including the inert case. **Done**: `backend/tests/test_composition_pin.py`.
5. `voice.py` is another agent's this turn: leave the stance override (`stance.owner-pin`) for a follow-up and say so.

## Progress
- 2026-11-11: the pin is code. `intent/pin.py` (the record, the order, the refusal, the page
  record), `intent/lead.py` and `intent/media_art.py` (extracted to keep `contract.py` inside its
  ceiling), `build_intent(..., pin=...)`, one conditional field on `Page` and `plan["pages[].pins"]`.
  Eleven tests, one per falsifier plus the setting's shape.
- 2026-11-11: the write path, closed on the owner's instruction. `services/layouts` was 587/587, so
  the two lines came from a real split, not a bigger budget: **rules** stay in `services/layouts`
  (now 558), **persistence** moved to `services/layout_store` (`get_layout`, `set_layout`; the one
  importer, `api/v1/layouts.py`, names the store). `pin` is now a schema-3 layout key, and
  `validate_layout` asks `intent.pin.read_pin` — one author of the shape, so a setting a save accepts
  is a pin the composer can honour. End to end: a saved pin leads the paper with
  `pinned-by-owner`; the same setting without the key leads with the material's answer.
- 2026-11-11: `read_pin` now refuses a pin key no reader honours, and a test proves the surface
  refuses a pin with no `at` before a paper is planned.
- 2026-11-11: `test_composition_lead.NO_SEQUENCE` is already stale at HEAD, so this task did not
  re-pin it.
- 2026-11-11: fourteen failures in `pytest -k "composition or compose"` are attributable to another
  agent's uncommitted `geometry.py`/`furniture.py`/`pagination.py` edits, not to the pin: with those
  files at HEAD and this task's files copied in, the same selection gives 12 passed, 3 skipped.

## Recall
### 2026-11-11T17:32:52+00:00 composition: RULE-006, INBOX, INBOX, INBOX, INBOX
<!-- `harness recall --domain D --for TASK-DK0001` appends one `### ` line per domain.
     The gate (check --fail-on-seam) requires a line per touched seam domain. -->

## Artifacts
- `backend/app/composition/intent/pin.py`, `intent/lead.py`, `intent/media_art.py`
- `backend/tests/test_composition_pin.py`
- `docs/adr/0086-the-pin-is-this-paper.md` (draft: `backend/app/composition/` is a gated tier)

## Claims
<!-- One row per claim. Every row needs a probe and a result. `not proved` is mandatory, even
     if it says "nothing beyond this row" - a claim without its negative is the defect this
     column exists to stop. `make audit-tasks` checks this file and every other.
     Legacy files still use the structured `- kind:` list below; both shapes are accepted. -->

| claim | probe | result | not proved |
|---|---|---|---|
| The pin decides the lead, and the lead's own record says so. | `cd backend && uv run pytest -q tests/test_composition_pin.py` -> `test_a_pinned_lead_leads_and_the_lead_decision_records_the_pin` | 11 passed, 0 failed | nothing checks the drawn page: the pin is a plan fact and no browser gate read it this turn |
| The inert case: no pin changes nothing. | the same 11 tests, `test_no_pin_records_nothing_and_the_contract_digest_is_unchanged`; and the same two-story material built in a `git worktree` at HEAD vs this tree | `pinned-by-owner` absent; digest `6ab09d5c094178e3` in both trees | `test_composition_lead.NO_SEQUENCE` is stale at HEAD for work this task does not own, so it is not the probe here |
| A pin that cannot be honoured refuses with both names. | `test_a_pinned_lead_that_cannot_print_refuses_naming_the_pin_and_the_material`, `test_a_must_print_story_that_cannot_print_refuses_instead_of_being_held` | 2 passed; `params["pin"]["value"]` and `params["offered"]["held"]` both present | the composer's `pin-refused` record is not asserted against a database in this task |
| A must-print story prints with a page range, and records itself there. | `test_a_must_print_story_prints_with_a_page_range_and_records_the_pin` | passes: `pages[].pins` on the page that opens the story, and `surface_plan(...)["pages"][i]["pins"]` | one material shape: three stories, two of which fit |
| The files this task grew stay inside their recorded ceilings. | `python3 scripts/check_sizes.py` | `contract.py` 1231 / 1239; 1 problem reported, `geometry.py` (another writer) | the ceiling is mechanical, not a judgement about the split |
| A pin is never inferred from a setting that is not a pin. | `test_a_pin_without_the_edition_it_is_for_is_refused_at_the_door`, `test_the_setting_carries_the_pin_under_its_own_key` | 2 passed | a hand-edited `profiles.layout` bypasses the validator, so the composer still refuses it at build time |
| A saved pin leads the paper, and the same setting with no pin does not. | `cd backend && uv run pytest -q tests/test_compose_intent.py -k saved_pin` -> `test_a_saved_pin_leads_the_paper_and_the_same_setting_without_one_does_not` | 1 passed through `validate_layout` -> `without_legacy_feed_keys` -> `_compose`: `lead.reason = {owner, pinned-by-owner, {what, value, at}}`; without the key, `lead.most-paragraphs` | one material shape (two stories, 3 and 9 paragraphs) and no database write: the rows are the slow file's job |
| The surface refuses a pin the composer could not replay. | `tests/test_composition_pin.py -k settings_surface or could_not_replay` | 3 refusals: no `at`, an unknown key, a string where a list belongs; 222 tests pass across the layout and composer suites | the route's 422 body is not asserted here; `test_layout_api_db.py` covers the shape of a 422 |
| The rules and the store are two modules, and the ceiling was not raised. | `python3 scripts/check_sizes.py` | `layouts.py` 587 -> 558; `layout_store.py` 63; 0 problems | the split is a judgement; the budget file is unchanged |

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
- none. The stance pin (`stance.owner-pin`) stays a follow-up: `voice.py` is the box agent's.

## Terminal Status
- **Current state:** the pin is implemented, tested, and inside the size ceilings; the ADR is a draft.
- **Next action:** the follow-up takes the stance pin (`stance.owner-pin`) once `voice.py` is free;
  a surface may offer the pin once the settings form ships it.
- **PR:** opened from this branch (`feat/composition-overhaul`).
- **Merge commit:** none yet.

## Verification

``` bash
make verify-fast
```

## Abandoned
Abandoned 2026-11-15: expired composition direction; any code it left goes at plan step 9 (owner approved archiving; manager call on the reviewed-but-unmerged files).
