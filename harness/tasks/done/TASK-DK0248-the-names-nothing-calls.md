---
id: TASK-DK0248
title: "The names nothing calls: delete them, or give them a consumer"
owner: "Dhruv Khatod"
branch: ""
base: "e4c30dcc53f28ff0fea05798a9723d3ac24ea507"
status: ABANDONED
subproject: "composition"
depends_on: ["TASK-DK0247"]
created: "2026-11-11"
updated: "2026-11-11"
---

## Goal

Eleven names in the composition tree are defined and have no production consumer. Each is a claim of a
safeguard that does not exist. Done means each one is either wired to a caller with a test, or deleted
with the sentence that promised it.

| name | where | state |
|---|---|---|
| `pagination.WIDOW_FILL_SHARE` | `pagination.py:39` | dead; the live rule is `geometry.MIN_END_LINES` (`geometry.py:286`), read at `pagination.py:666,669` |
| `segments.SHORT_BLOCK_KINDS` | `segments.py:96` | dead |
| `geometry.HEADING_LOOKAHEAD_PX` | `geometry.py:289` | dead |
| `archetypes.BRIEFS_ITEMS` | `archetypes.py:119` | dead beside the live `MIN_ITEMS_PER_PAGE`/`MAX_ITEMS_PER_PAGE` |
| `pagination.heights_from` | `pagination.py:822` | dead |
| `claims.accounting_gaps` | `claims.py:140` | dead wrapper over `accounting_balance`, which the manifest calls directly |
| `ledger.SUPPORTED_KINDS` | `ledger.py:42` | dead; `_unsupported_findings` reads `ledger.unresolved` |
| `report.diagnose_overflow` | `report.py:160` | tests only; the verdict path never asks it |
| `vocabulary.consumer_of` | `vocabulary.py:623` | dead (TASK-DK0247 decides its fate) |
| `furniture.table` | `furniture.py:105` | dead (TASK-DK0243 wires it) |
| `pages.plan_sequence` | `pages.py:499` | dead (TASK-DK0241 wires it) |

## Non-goals

No behaviour change for any name that is deleted: a dead name has no reader. Does not delete anything
S2 classes `kept`/`necessary`, and does not touch a *measured* code (Q82 §2).

## Definition
- **Assumptions and readings:** audit rows 6, 7, 19, 20b, 23, 25, plus the sweep's four stragglers. Most
  of these are the residue of a rule that was replaced: the old threshold, the old kind list, a wrapper.
  Deleting them is debloating, which `AGENTS.md` says is part of the job and not a later pass.
- **Questions asked:** none for the deletions; Q96 for `furniture.table` and Q94 for `plan_sequence`,
  both of which are wired by their own tasks, not deleted here.
- **Beyond the ask:** `SUPPORTED_KINDS` is the one deletion that needs a decision, not a sweep: if the
  ledger *should* say which kinds it can read, the tuple gets a consumer in `_unsupported_findings`;
  if the ledger can read any kind, the tuple is a lie and goes.
- **Raw material:** the table above; `scripts/check_sizes.py` (dev-only paths are exempt); the audit's
  § "How to re-run this".
- **Method and tools:** delete, then run the composition tests. For `SUPPORTED_KINDS` and
  `diagnose_overflow`, a decision first: a name that reports a fact no consumer states is a candidate
  for wiring (TASK-DK0247's register will report it either way).
- **Independent proof:** the sweep must print zero lines for these eleven once the task lands, and the
  full composition suite must be unchanged — tests unchanged is the proof that a deletion deleted only
  a name.
- **Rewritten ask:** "Delete the names nothing calls, or wire the two whose fact a reader needs, and
  leave the tree with no name that reads as a safeguard it does not have."

## Budget
- max_attempts: 2
- max_duration: 2h
- max_tool_calls: 40

## Exception policy
- on_verification_failure: retry_once_then_block
- on_seam_warning: recall_rules_then_continue
- on_budget_exhausted: block_with_incomplete_list

## Plan
1. Decide `SUPPORTED_KINDS` and `diagnose_overflow` (wire or delete), and record the reason.
2. Delete the six unambiguous dead constants.
3. Delete `accounting_gaps` only after `test_slice_manifest.py:228,244` move to `accounting_balance`
   (they are its only callers).
4. Run the composition suite; assert the diff is names only, no test edits except the two above.
5. Write the sweep's zero-line result into Claims.

## Progress
- 2026-11-11: filed from `docs/studies/composition-decisions.md` § "The rows whose rule is not consulted".

## Recall
### 2026-11-11T11:31:16+00:00 composition: RULE-006, INBOX, INBOX, INBOX, INBOX

## Artifacts

## Claims

| claim | probe | result | not proved |
|---|---|---|---|
| the eleven names are gone or wired | `uv run python scripts/check_decision_consumers.py` | <0 lines for these> | that no *other* name in the tree is dead; the register covers the sixteen decision surfaces, not every symbol |
| no behaviour changed | `uv run pytest backend/tests/test_composition_*.py -q` | <same count as before> | the four bound snapshots; the plans should be byte-identical, which is worth a diff |

## Blockers
- none

## Terminal Status
- **Current state:** not started.
- **Next action:** step 1, the two decisions.
- **PR:**
- **Merge commit:**

## Verification

``` bash
uv run pytest backend/tests/test_composition_intent.py backend/tests/test_composition_ledger_boundaries.py -q
```

## Abandoned
Abandoned 2026-11-15: expired composition direction (docs/README.md).
