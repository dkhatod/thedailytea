---
id: TASK-DK0175
title: "Fill a block's spare slots from the archive"
owner: "Dhruv Khatod"
branch: ""
base: "709917e"        # HEAD sha at task creation; the gate diffs base..HEAD
status: DONE
subproject: "composition"
depends_on: []        # ADR-0059; the settings surface already offered the flag
created: "2026-11-08"
updated: "2026-11-11"
---

## Goal

`allow_archive` stops being a stored key nobody reads. A block with the flag
prints up to its `max` from items **outside the section's window that never
printed**, in rank order, only into slots the window did not fill — and the paper
says so: an `archive` included reason, and no window-cut count for an item it
actually printed.

## Non-goals

- A section-level `fallback: "older_items"` key (the reserved slot in
  `docs/composition.md` §4). The flag readers have is per block, and per block
  is the scope that answers "this rail is short".
- Any change to the ordinary window, seen, duplicate, cap or claim rules.
- A new look, a new ranker, or a new selection stage.
- Reprinting: an archive item must still be one the paper has **never** shown.

## Definition
- **Assumptions and readings:** Reading: `allow_archive` is read by nothing, so a rail that is short stays short. Interpretations seen: (a) fill from the archive inside the same block, (b) add a section-level fallback key, (c) leave it and hide the control. Chose (a) because the flag readers already have is per block, and per block is the only scope that answers "this rail is short" without changing the window's meaning.
- **Questions asked:** The owner's audit of the settings surface (14 controls, 11 honoured) chose this task. Asked: should the fill take a section key or the block flag — answer: the block flag, since the reserve is per rail. No question on the reason code: it follows docs/composition.md's closed set.
- **Beyond the ask:** a top engineer also fixes what the audit turned up around
  the flag: the surface offered "Also use the archive" on a `contents` block,
  where a pointer has no items to fill, so the save path now refuses it and the
  form stops sending it. And the two docs that drifted — the settings-surface
  table that promised holdover and filler controls, and ADR-0044's size list
  that predates the contents reservation — are corrected in the same diff.
- **Raw material:** `selection.py`'s main loop (the fill slots in after
  `blocks_for_section`), `pipeline.select` (which owns the window and the seen
  set and must not be bypassed), `blocks_of` (the `allow_archive` key was already
  parsed into nothing), the surface's own wording in `summary.ts`, and the
  `edition_cuts`/`cut_window_count` accounting that the promise would otherwise
  contradict.
- **Method and tools:** policy first, unit tests against `archive.fill` with
  constructed candidates; then the wire, proved through `ComposeService.compose`
  and read back from `edition_items` and `editions.cut_window_count`. Every guard
  gets its own test, one per rule (in-window, seen, canonical URL, claimed,
  repeat, contents, cap, max, own selection).
- **Independent proof:** `test_archive_fill.py` (13 tests) holds the policy;
  `test_archive_compose.py` (5 tests) holds the wire, including the reason tuple
  and the window count; `test_layout_contents.py` holds the refusal;
  `layout.test.ts` holds the form. Every existing test passes unmoved, so an
  unflagged paper is byte-identical.
- **Rewritten ask:** "Make `allow_archive` keep the promise the settings surface
  makes — an older, never-printed item fills a block's spare slots — with the
  edition's window count still true, the flag refused where it cannot apply, and
  the drifted settings docs corrected."

## Budget
- max_attempts: 3
- max_duration: 4h
- max_tool_calls: 250

## Exception policy
- on_verification_failure: retry_once_then_block
- on_seam_warning: recall_rules_then_continue
- on_budget_exhausted: block_with_incomplete_list

## Plan
1. `BlockSpec.allow_archive`, parsed from the block (it was validated and stored,
   never read).
2. `app/services/archive.py` — `fill()`: the policy, pure, one guard per rule.
3. `selection.py` — run the fill after assignment, extend the section's selected
   set, subtract what it printed from the window-cut set, count it against the
   edition ceiling, and give the item the `archive` reason.
4. `layouts.py` — refuse `allow_archive: true` on a contents block; keep `false`
   valid for papers saved before the rule.
5. Frontend — hide the checkbox on a contents block, and stop the form sending it
   there.
6. Docs: `composition.md` §2/§5, `composer-extensibility.md` §9 (rebuilt: what the
   surface offers today, and which keys are author-only), ADR-0044 §2, ADR-0059.

## Progress
- 2026-11-08: audited the surface against the composer. 11 of 14 controls were
  honored; `allow_archive` was read by nothing in the backend, while
  `summary.ts` printed the rule it should follow. That audit is what chose this
  task.
- 2026-11-08: policy written first, and the first red test found a real hole —
  `fill` checked the seen *sets* but not `seen.item_id`, so an item that printed
  in an earlier edition was fillable. One guard fixed it.
- 2026-11-08: the wire needed no change to `pipeline.select`, which is the point:
  the window stays the ordinary pass's decision, and the fill cannot bypass it.
- 2026-11-08: `test_archive_compose.py` proved the reason tuple carries `archive`
  and not `within_window`, and that `cut_window_count` drops from 2 to 1 when the
  fill prints one of the two old items.
- 2026-11-08: `make verify-fast` green on the final revision (1225 passed, Pyrefly
  0, svelte-check 0); full backend suite 1615 passed, 6 skipped.

## Recall
### 2026-11-08T00:00:00+00:00 composition: RULE-006, RULE-007, ADR-0052, ADR-0056

## Artifacts
- ADR: `docs/adr/0059-a-blocks-spare-slots-come-from-the-archive.md` (accepted)
- Policy: `backend/app/services/archive.py`
- Proof: `backend/tests/test_archive_fill.py`, `backend/tests/test_archive_compose.py`

## Claims
- kind: command_ran
  command: uv run pytest backend/tests -q
  result: pass (1615 passed, 6 skipped)
- kind: command_ran
  command: make verify-fast
  result: pass (1225 passed, Pyrefly 0 errors, svelte-check 0 errors)
- kind: criterion_met
  criterion: a flagged block prints an older, never-printed item in its spare
    slots and says why
  evidence: test_archive_compose.py asserts the printed titles and the reason
    codes `matched_feed, archive, unseen, ...` with `params.window`
- kind: criterion_met
  criterion: the edition's window count stays true after a fill
  evidence: test_a_printed_archive_item_leaves_the_window_count asserts
    cut_window_count == 1 (was 2)
- kind: criterion_met
  criterion: the fill never displaces, never reprints, never exceeds a bound
  evidence: test_archive_fill.py — one test per rule (in-window, seen, canonical
    URL, claimed, repeat, contents, cap, max, own selection, full block)
- kind: criterion_met
  criterion: an unflagged paper is unchanged
  evidence: every pre-existing backend test passes with no assertion changed;
    COMPOSER_VERSION stays 8, because the placement contract is unchanged.

## Blockers
- none

## Terminal Status
- **Current state:** work complete, awaiting review
- **Next action:** review; then decide whether the removed surface rows
  (holdovers, filler) get their own tasks, or the design is dropped.
- **PR:**
- **Merge commit:**

## Verification

``` bash
make verify-fast
uv run pytest backend/tests -q
```
- **PR:** https://github.com/dkhatod/thedailytea/pull/101
