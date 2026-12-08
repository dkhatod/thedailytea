---
id: TASK-DK0247
title: "The registers must be checked: emitted ⊆ declared, and every decision has a consumer"
owner: "Dhruv Khatod"
branch: ""
base: "e4c30dcc53f28ff0fea05798a9723d3ac24ea507"
status: ABANDONED
subproject: "composition"
depends_on: []
created: "2026-11-11"
updated: "2026-11-11"
---

## Goal

Two registers in the tree promise that they are checked and are not.

1. `segments.py:187` says "a code not declared here is a test failure" about `BOUNDARY_CODES`
   (`segments.py:189`) and `EXCLUSION_CODES` (`segments.py:205`). One test reads the tuples
   (`test_composition_vocabulary.py:364`) and asks a different question — whether a *dropped* code is
   still reachable. Nothing compares an emitted code against the declared set.
2. `vocabulary.consumer_of` (`vocabulary.py:623`) and its data `FAMILY_CONSUMER`
   (`vocabulary.py:64`) name who reads each registered name. Nothing calls either.

Done means a test fails when an emitted code is undeclared, a test fails when a decision rule has no
production consumer, and every registered row's consumer is a fact rather than a string.

## Non-goals

No new vocabulary, no re-classification of S2's rows, no deletion on this pass (Q82 §2: a red row is an
agenda item). Does not audit the profile.

## Definition
- **Assumptions and readings:** audit rows 14 and 25. Both are "a register that is not read is a
  proposal about auditing". The audit's own method (control → evidence → exception) is the shape: the
  control is the register, the evidence is a grep of the tree, the exception is the test.
- **Questions asked:** none — Q82 §4 and the study's § "The seed" already decided the mechanism.
- **Beyond the ask:** the decision register (`docs/studies/composition-decisions.md` § "The seed") is a
  list of surface → module → symbol, and the check over it is ~40 lines of `ast` + `re`. That turns the
  next `allowed_looks` from a reviewer's find into a failed test.
- **Raw material:** `intent/segments.py:189,205`; `intent/vocabulary.py:64,613,623`;
  `backend/tests/test_composition_vocabulary.py`; the audit's § "The seed".
- **Method and tools:** two failing tests first: one that emits a code outside the tuples (a fixture
  with an image whose repeat is suppressed) and one that deletes a symbol's only caller in a scratch
  copy and expects the register check to report it. `[test]`.
- **Independent proof:** the audit's own sweep already names the exceptions the second test must catch:
  `plan_sequence`, `furniture.table`, `accounting_gaps`, `SUPPORTED_KINDS`, `diagnose_overflow`,
  `consumer_of`, `SHORT_BLOCK_KINDS`, `WIDOW_FILL_SHARE`, `HEADING_LOOKAHEAD_PX`, `BRIEFS_ITEMS`,
  `heights_from`. A first run that reports exactly those eleven lines is the oracle.
- **Rewritten ask:** "Make the tree's claims about itself checkable: the code register is closed against
  what is emitted, and the decision register is closed against what is called."

## Budget
- max_attempts: 3
- max_duration: 2h
- max_tool_calls: 45

## Exception policy
- on_verification_failure: retry_once_then_block
- on_seam_warning: recall_rules_then_continue
- on_budget_exhausted: block_with_incomplete_list

## Plan
1. `DECISION_SURFACES` as data (in the study's table order), with the module and symbol per row.
2. `scripts/check_decision_consumers.py`: the sweep from the study's § "The seed", returning a list.
3. A test that runs it and asserts the list is `[]` — which cannot pass until TASK-DK0248 is fixed, so
   it lands with an explicit allow-list naming the eleven, and each removal is a red test first.
4. The emitted-code test: `set(codes emitted by the fixtures) <= set(BOUNDARY_CODES) | set(EXCLUSION_CODES)`.
5. `consumer_of` either becomes the register test's oracle or is deleted.

## Progress
- 2026-11-11: filed from `docs/studies/composition-decisions.md` rows 14 and 25.

## Recall

## Artifacts

## Claims

| claim | probe | result | not proved |
|---|---|---|---|
| an undeclared code fails a test | the new test, run with `boundary.duplicate-figure` still undeclared | <red> | that every path which emits a code goes through the fixture; the four snapshots are the bound evidence |
| a decision with no consumer is reported | `uv run python scripts/check_decision_consumers.py` | <11 lines> | whether the named consumer is on the production *path*; that needs a human, per the study |

## Blockers
- none

## Terminal Status
- **Current state:** not started.
- **Next action:** step 1 and step 2.
- **PR:**
- **Merge commit:**

## Verification

``` bash
uv run pytest backend/tests/test_composition_vocabulary.py backend/tests/test_composition_segments.py -q
```

- **Narrowed after the dead-name gate landed (Q100).** `scripts/check_dead_names.py` + 
  `backend/tests/test_composition_dead_names.py` now prove "nothing calls this" at **symbol** granularity, for every
  module-level `def`/`class`/`Final` in `backend/app/composition/**`. So this task keeps only its unique half: **which call
  site** reaches a surface, and whether the register's named consumer is a real one. It must **consume** the sweep rather
  than write a second one — two implementations of "does anything call this" is the duplication defect it exists to find.
- **Seed row 19 is wrong.** It expected `_unsupported_findings` to consult `SUPPORTED_KINDS`; that wiring would *suppress*
  real findings (a `paragraph` with no text is `ledger.unresolved`, and `paragraph` is in the tuple). The dead-name task
  deleted the tuple instead, correctly. Correct the seed table before using it.

## Abandoned
Abandoned 2026-11-15: expired composition direction (docs/README.md).
