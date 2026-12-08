---
id: TASK-DK0337
title: "three guards under-fire: a device lost to 0.7px, a bar below one page, a fold with no record"
owner: "Dhruv Khatod"
branch: ""
base: "a372688a4a87b8c2b521fafd3a74fbe160780ab9"        # HEAD sha at task creation; the gate diffs base..HEAD
status: ABANDONED
subproject: "composition"        # foundation | ingestion | composition | layout | onboarding
depends_on: []        # e.g. ["TASK-041"]
created: "2026-11-11"
updated: "2026-11-11"
---

## Goal

Three rules that exist on paper and cannot fire — or fire at the wrong threshold — on the paper. Each is named by a test that
refused to be re-derived, and each is a real defect rather than a stale expectation.

## Non-goals

`contract.py`, `pin.py`, `vocabulary.py`, `repositories/profiles.py` and `services/compose*.py` are
the pin agent's; the feature bar's honest fix crosses into `contract.py`, so it is reported, not
written. `MIN_PAGE_BLOCKS` is the contract's floor for a story, not a page's capacity, and stays.
No fold rule changes: the fold's guard was measured, not judged.

## Definition

**Reading.** The pin re-derivation refused four tests as **composition** findings. Three are guards; the fourth (the
`publisher_label` string) belongs to `DK0327`. The three:

1. **`balance_move` ×2 — a device withheld for 0.7px.** The pull quote on page 2 is withheld with
   `device.withheld-for-space {room: 0.7, needed: 40}`, and the balance move that empties the page **does not retry it**. So a
   page is emptied to rebalance and the device that could fill it stays out over **seven tenths of a pixel**. Identical before
   the capacity change, so it is old, not new.
2. **`page_roles` — the bar is below one page.** *(Corrected by the agent working it: `FEATURE_BLOCKS` is **16** —
   `MIN_PAGE_BLOCKS × 2` with `MIN_PAGE_BLOCKS = 8` — not 40, which was a misreading in this task's first draft.)* A measured
   sweep puts the required bar in **[22, 30]**: at 21, page 1's own 21 blocks earn the feature and the test goes red; at 40 or 42,
   two reds. So the bar is **this profile's page capacity in blocks, computed** — a literal cannot satisfy the test it must keep,
   whichever literal is chosen. The rule still never fires today, for the reason in the sentence above: the threshold is under
   the quantity it compares against. (2026-11-11, `a0ed49f5`.)
3. **`page_head` — a fold with no record.** A page that is **9% full** emits **no fold record at all**, before and after the
   capacity change. Either the fold is not happening (and a 9%-full page should fold) or it happens without a record, which
   makes the fold unaccountable.

**Assumptions.** (1) A device withheld by a sub-pixel margin is a threshold bug, not a decision: the threshold should be a
**line** (or a device's minimum), never a float that rounds to zero. (2) A threshold that compares against a page's capacity must
be **recomputed from the page** — `FEATURE_BLOCKS` as a constant is the defect, not its value. (3) A fold that moves a page
**must** leave a record; a fold that cannot happen must say why (a share too large, a rule that refuses), and 9% is below any
sane floor.

**Rewritten ask.** Fix each at its threshold, prove each fires **and** that its legitimate neighbour still does not, and keep the
three tests that found them.

**Falsifiers.**

1. **The device**: a page with a pull quote that fits after the balance move **places it**; a page where it genuinely cannot fit
   withholds it with a reason whose `room` is a **meaningful** number (≥ one line), never 0.7.
2. **The feature bar**: the rule fires on a page that carries more blocks than a page can hold at the plan's own capacity, and
   the threshold is **computed** (a page's block capacity), not a literal; a mutation that restores `40` makes it unable to fire
   and turns the test red.
3. **The fold**: a 9%-full page that continues the story **folds with a record** naming the pages and the share, or records why it
   cannot; a page that legitimately does not fold records nothing and the test says which case it is.
4. All three original tests pass **without their assertions being relaxed** — the numbers change, the claims do not.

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

- **Consumer and outcome:** the paginator's artifact (`Fitted.repeats`), the fold pass's finding
  stream (`page.folded`) and the role a contract states (`Page.reason`/`Page.refused`) are what
  read these thresholds: a reader sees a repeat, a renumbered page, or a page labelled for
  material it lacks.
- **Plausible failure:** a threshold fixed by moving the number that satisfies its test, with the
  neighbour that must still fire never re-asked (class 3); a record left claiming a refusal the
  artifact contradicts (class 8); a bar computed from paper A and applied to paper B.
- **Falsifier:** each guard's original test, unrelaxed, plus a mutation that restores the defect
  and turns it red, plus one neighbour fixture per guard that must still refuse.

## Plan

1. Read `pagination.py`'s balance move, `pages.FEATURE_BLOCKS`, and the fold's record path before changing either.
2. Fix each threshold at its source; a constant that compares against a page becomes a computed capacity.
3. The four falsifiers; the three original tests kept as they were written.

## Progress
- 2026-11-11: read the handoff and verified each fact. `FEATURE_BLOCKS` is 16, not 40.
- 2026-11-11: device guard fixed — `_carried_devices` plus the `withheld` list; the repeat travels
  with its block into the page the balance move rebuilds, and the stale refusal is withdrawn.
  `balance_move` 2/2 green unrelaxed; new neighbour test (500px repeat, `room_px` 150.7).
- 2026-11-11: fold guard *measured* — the reproduction is refused by **fit** (770.0px against
  750.66), not by the guard. `RENUMBERING[3]` 700 -> 660 (merge 730.0px) makes it fold;
  `page.folded {page: 3, into: 2, share: 0.093}`, and the test now asserts that record and the
  fit refusal at 700.
- 2026-11-11: feature bar **split** on the owner's answer (B, further than B): `FEATURE_BLOCKS`
  deleted; `FEATURE_ITEM_BLOCKS` (item scale, paper-blind, two of the contract's page floor) and
  `page_blocks(box, profile)` (page scale, the blocks a reading page holds on the box it is drawn
  on). A `PageMaterial` now carries its `box`; `_page_role` receives the material the caller built,
  because the paper is unknown where it was built. Measured 22 blocks on A4, 11 on the phone for the
  same 60-block read. `-k composition`: 910 passed, 9 skipped, 0 failed. `contract.py` 1250 -> 1245.

## Recall
### 2026-11-11T18:07:53+00:00 composition: RULE-006, INBOX, INBOX, INBOX, INBOX
<!-- `harness recall --domain D --for TASK-DK0001` appends one `### ` line per domain.
     The gate (check --fail-on-seam) requires a line per touched seam domain. -->

## Artifacts
- `harness-local/questions.md` (DK0337 section: the bar's seam, and what a fold needs).
- Captures `53b2300a`, `559b0789`, `c355772b`, `cf863e3f` in `harness-local/inbox/2026-11-11.jsonl`.
- No PR yet.

## Claims
<!-- One row per claim. Every row needs a probe and a result. `not proved` is mandatory, even
     if it says "nothing beyond this row" - a claim without its negative is the defect this
     column exists to stop. `make audit-tasks` checks this file and every other.
     Legacy files still use the structured `- kind:` list below; both shapes are accepted. -->

| claim | probe | result | not proved |
|---|---|---|---|
| A device withheld for space prints when the balance move brings its block to a page with room | `uv run pytest tests/test_composition_balance_move.py -q` -> 3 passed | page 3 states `repeats == (("pull_quote", 40.0),)`, `repeats_from == (2,)`, charged 300+30+40 | a withheld device whose block moves by a boundary split or a fold is not carried; only the balance move is |
| The retry is not a promise: a repeat that cannot fit is still withheld, with a real shortfall | same run -> `test_a_repeat_that_does_not_fit_beside_its_block_is_withheld_and_says_by_how_much` | `room_px == 150.7`, `needed_px == 500.0`, prints 0 times | not proved that every genuine refusal states room >= one line; one numbered case is |
| The device fix is what makes those two tests pass | `python /tmp/dk0337/mut.py` (`_carried_devices -> []`) -> 2 failed, 1 passed | both `balance_move` tests red | nothing beyond those two tests |
| The fold fixture reaches the fold, and the record names its pages and share | `uv run pytest tests/test_composition_page_head.py -q` -> 5 passed | `page.folded {page: 3, into: 2, share: 0.093}`; merge 730.0px inside 750.66 | the 9%-page fold was never reached with the reproduction's own heights; the fixture is one number away |
| The fold's guard is not what refuses the reproduction | same run -> the 700 variant assertion | `page.thin.accidental`, "it does not fit into the page before it", no `page.folded` | not proved that no other shape folds; one shape does, and it is now the fixture |
| The fold test binds its subject | `python /tmp/dk0337/mut2.py` (700 restored) -> 1 failed | the head test is red without the fold | nothing beyond that fixture |
| The feature bar cannot fire at 16 blocks | `uv run pytest -k composition -q` -> 1 failed, 907 passed | the only red is `test_the_second_half_of_a_long_story_cannot_carry_the_lead_s_feature` | **not fixed**: the bar's computation needs the drawn box, which this seam does not carry |
| The feature bar is two computed thresholds, one per scale, and neither is a literal | `uv run pytest -k composition -q` -> 910 passed, 9 skipped | `page_blocks` = 22 on A4 / 11 on the phone for the same 60-block read; `FEATURE_ITEM_BLOCKS` = 2 x the contract floor | the stance carries no page height, so the item bar is the contract's floor rather than a stance size; a stance-shaped bar would need a page in the stance |
| Patching one threshold reddens only its own test | `python /tmp/dk0337/split.py item` -> 1 failed, 11 passed; `python /tmp/dk0337/split.py page` -> 2 failed, 10 passed | item bar -> 999 reddens only the tie-break; page bar -> 999 reddens only the two page-scale feature tests | nothing beyond those two tests; other roles were not probed |
| Ruff, Pyrefly and the size budget | `uv run ruff check` (my four files), `uv run pyrefly check` (three modules), `python3 scripts/check_sizes.py` | 0 errors in my code; 604 files, 0 problems; `contract.py` 1245/1251 | `ruff check` on `contract.py` still reports one pre-existing E501 at line 970 (the pin agent's, unchanged by this task) |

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
- none. The feature bar's seam was answered (owner's Q1 answer: thread the box, delete the shared
  constant, two named scales) and landed in `96fbd5db`.

## Terminal Status
- **Current state:** all three guards fixed or measured; `-k composition` green (910 passed).
- **Next action:** the round (the owner runs it). `DK0340` waits for `plan.py` to be free.
- **PR:** none yet.
- **Merge commit:** none.

## Verification

``` bash
make verify-fast
```

## Abandoned
Abandoned 2026-11-15: expired composition direction (docs/README.md).
