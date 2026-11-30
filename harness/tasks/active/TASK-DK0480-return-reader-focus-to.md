---
id: TASK-DK0480
title: "Return Reader focus to the exact opener"
owner: "Dhruv Khatod"
branch: ""
base: "b1553e688ee5b600be2c8c97c54e00f10eaaaf39"        # HEAD sha at task creation; the gate diffs base..HEAD
status: NOT_STARTED
subproject: "layout"        # foundation | ingestion | composition | layout | onboarding
depends_on: []        # e.g. ["TASK-041"]
created: "2026-11-26"
updated: "2026-11-26"
---

## Goal

Return keyboard focus to the exact control that opened Reader when that control is still available. Distinguish repeated controls for one article on a sheet.

## Non-goals

Do not change pinned-version loading, paragraph resume, layout, or the frozen DK0477 candidate. Do not change the fallback when the opener is gone without owner review.

## Definition

- **Assumptions and readings:** The same item can have two distinct labelled controls on one sheet. A sheet and item identify neither control uniquely.
- **Questions asked:** The reviewer asked whether this blocks DK0477. The manager checked the exact base, narrowed the tested claim, and kept this defect separate. Align on fallback behavior before implementation if the current behavior must change.
- **Beyond the ask:** Preserve a keyboard reader’s place in the paper, not just focus somewhere on the same article.
- **Raw material:** Start from `b1553e68`, the P2 duplicate-heading fixture, the controls emitted by `Primitive.svelte`, and `closeArticle` in `frontend/src/lib/reader/state.svelte.ts`.
- **Method and tools:** Trace focus across opening, closing and remount. Use a scoped keyboard browser regression on the second opener, and retain a valid first-opener case.
- **Independent proof:** The actual active element returns to the exact second opener after keyboard close. The regression fails on the exact base, and a disconnected opener does not receive focus.
- **Rewritten ask:** Verify and fix exact opener focus for repeated Reader controls. Prefer the live opener when valid. Keep the existing fallback where possible. Prove the result on the real keyboard path.

## Budget

Use an isolated worktree and a single guarded executable slot. No run or edit scheduled yet.

## Exception policy
- on_verification_failure: retry_once_then_block
- on_seam_warning: recall_rules_then_continue

## Evidence plan

- **Consumer and outcome:** A keyboard reader closes Reader and can continue from the same control.
- **Plausible failure:** The check only compares item identity, or a stale opener steals focus after a sheet change.
- **Falsifier:** Navigate to the second same-item control on one sheet, open it with the keyboard, close Reader, and assert the identity of the actual focused element. Include a valid first opener and an absent opener.

## Plan

1. Recall the frontend guidance. Review `closeArticle` callers and the existing browser fixture. Align on focus fallback if the fix changes it.
2. Run a failing keyboard regression before implementation. Prefer the existing opener identity over a new public contract if it covers the case.
3. Verify the narrow candidate and run its required frontend gate before review. Keep DK0477 evidence unchanged.

## Progress

- 2026-11-26: Split this pre-existing issue from DK0477. The independent reviewer and manager verified the exact-base lookup selects the first same-item control on the sheet. A browser reproduction is still due.

## Recall

## Artifacts

- `harness-local/inbox/oaknova.md`: PinnedReaderReview terminal and ruling addendum, 2026-11-26.

## Claims

| Claim | Probe | Result | Not proved |
|---|---|---|---|
| The same-item selector can select the wrong opener before the Reader patch. | `git show b1553e68:frontend/src/lib/reader/state.svelte.ts`; reviewer’s P2 fixture trace | Base query uses the first match by item and sheet. P2 has two controls for that item. | A keyboard browser reproduction or a fix. |

## Blockers

- No implementation scheduled. Keep the Reader release candidate frozen.

## Terminal Status

- **Current state:** Defined, not started.
- **Next action:** Recall and scope a keyboard regression on a separate worktree.
- **PR:** None.
- **Merge commit:** None.

## Verification

Planned: targeted keyboard browser red/green and final frontend gate.
