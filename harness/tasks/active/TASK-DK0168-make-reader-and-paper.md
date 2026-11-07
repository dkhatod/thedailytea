---
id: TASK-DK0168
title: "Make reader and paper surfaces state explicit"
owner: "Dhruv Khatod"
branch: ""
base: "0c3ea9af7f69a51b6c846eb7f7df79c895371990"        # HEAD sha at task creation; the gate diffs base..HEAD
status: IN_PROGRESS
subproject: "frontend"        # foundation | ingestion | composition | layout | onboarding
depends_on: ["TASK-DK0164"]        # and DK0030/DK0032 paused: same reader files
created: "2026-11-07"
updated: "2026-11-07"
---

## Goal

Three frontend surfaces encode "which single thing is happening now" as several
independent fields. Done means each is one value, and the illegal combinations
are unrepresentable:

1. **Reader motion.** `ReaderState`
   (`frontend/src/lib/reader/state.svelte.ts`) holds 66 mutable fields. Exactly
   one of `flip`, `slide`, `hero`, `zoomTarget`, `edgeIntent`, `pull`,
   `wheelRun`, `drag` is meaningful at a time, gated by `animating`, `glide`,
   `zoomMove`, `pullSettling`, `wheelMuted`, `zoomStop`. Nothing declares that.
   The enforcement is spread over 27 exports in `commands/navigate.ts` plus
   `input.ts`, and the five cleanup verbs — `cancelCoverOpen`,
   `cancelPreview`, `finishPreview`, `applyFlipLanding`, `scheduleSnap` — exist
   because "cancel whatever runs" is not one edge.
2. **`SourceManager`.** Four fields for three per-row states
   (`frontend/src/lib/paper/SourceManager.svelte:63–68`): one source can be
   `fetching` and `removing` at once, and shows two spinners.
3. **`NotebookSurface`.** Five nullable fields for one visible overlay
   (`contextMenu`, `paletteOpen`, `popOut`, `wiki`, `referenceTrail`,
   `:112–242`), plus `openKeys`/`past`/`future` as three raw arrays with no
   `canGoBack`/`canGoForward` derivation.

## Non-goals

- **No reader or overlay behaviour change.** If a gesture, timing, easing or landing position changes, the refactor went too far. The owner approved the SourceManager action-exclusion behavior change described below.
- The note write queue and the prepare scene's stage → TASK-DK0166.
- The `jobs` table and `editions.status` → TASK-DK0167.
- `camera.ts`, `flip.ts`, `readerModel.ts`, `desk.ts`, `layout/*` are already
  pure and tested; they are not restructured. Only the *state that drives them*
  changes.
- No new animation, no new overlay, no new source action.
- `prefetch.ts`, `readingCache.ts`, `delivery.ts`, `Media.svelte` and
  `store.svelte.ts` are deliberately left alone: each is a 2- or 3-state flag or
  a cache with a logical clock, not a machine. Record that reasoning in a code
  comment at each site so the next audit does not reopen them.

## Definition

Owner decision: SourceManager may start before TASK-DK0164 merges because its UI change is independent of composition. Prevent concurrent fetch and remove for the same source, while allowing actions on different sources. This is an intentional behavior change. Reader work remains blocked on the reader tasks, and the other steps retain their original sequencing.

Owner decisions (2026-11-07): three tasks by subproject; start after
TASK-DK0164 lands; **the reader refactor is included in this task** despite the
open overlap with TASK-DK0030 and TASK-DK0032, which touch the same three files.
That conflict risk is accepted, not overlooked.

- **Beyond the ask:** for the reader, do not merely group the eight fields into
  a union — make the *cleanup* one edge. Replace the five `cancel*`/`finish*`
  verbs with a single `settle(r)` transition that lands or cancels whatever the
  union holds, so a new motion kind cannot be added without answering how it
  settles. For `NotebookSurface`, derive `canGoBack`/`canGoForward` from the
  history rather than letting each call site test `past.length`.
- **Raw material:** `frontend/src/lib/reader/state.svelte.ts` `:174–` (the
  "transient motion" and "gesture and input state" blocks) and `:122`
  (`saveState`, the one place a closed union already exists — use it as the
  local precedent for the shape); the existing suites that must not change:
  `readerModel.test.ts`, `gestures.test.ts`, `navigate.test.ts`,
  `reader.render.test.ts`, `frontend/tests/reader.e2e.ts`,
  `frontend/tests/magazine-choreography.e2e.ts`; `docs/reader-rebuild-design.md`
  (Camera and movement); ADR-0014/ADR-0015.
- **Method and tools:** refactor first with tests green throughout — no test may
  be edited to accommodate a new field name unless the edit is listed and
  justified in `## Claims`; `svelte-check` on every step; `make verify-fast`;
  `make verify-full` last, which is the only e2e proof in this repo (CI runs no
  Playwright).
- **Independent proof:** (a) the reader's existing unit and e2e suites pass with
  **zero or justified-only** diffs — the diff of the test files is itself the
  claim; (b) a `@ts-expect-error` block proving two motions cannot be held at
  once; (c) the e2e choreography tests (`magazine-choreography.e2e.ts`) measure
  timing from the outside, so a regression in the refactor shows as a number, not
  as an opinion.
- **Rewritten ask:** give the reader one `motion` value
  (`null | Flip | Slide | CoverFlight | ZoomTarget | Edge | Drag | Wheel`) plus
  one `settle()` transition, and delete the parallel boolean gates that encode
  its sub-phases. Give `SourceManager` a `Map<sourceId, 'fetching' | 'removing'>`.
  Give `NotebookSurface` one `overlay` union and derived back/forward flags.
  Leave the five small flags alone and say why in a comment.

## Budget
- max_attempts: 3
- max_duration: 4h
- max_tool_calls: 50

## Exception policy
- on_verification_failure: retry_once_then_block
- on_seam_warning: recall_rules_then_continue
- on_budget_exhausted: block_with_incomplete_list

## Plan

Start only the independent SourceManager step now. The remaining steps wait until TASK-DK0164 has merged and the tree is clean. Reader work also waits until TASK-DK0030/DK0032 are closed or explicitly paused: it rewrites `state.svelte.ts`, `commands/navigate.ts` and `input.ts`, the same three files.

1. `SourceManager`: replace the two nullable-id fields with one `Map`. Smallest,
   least conflict. Flip green.
2. `NotebookSurface`: collapse the five overlay fields into one union; derive
   `canGoBack`/`canGoForward`. Flip green.
3. Reader, in two passes so the diff stays reviewable:
   1. introduce the `motion` union beside the existing fields and move only
      `flip` + `slide` into it;
   2. move `hero`, `zoomTarget`, `edgeIntent`, `pull`, `wheelRun`, `drag`, delete
      the sub-phase booleans, and replace the five verbs with `settle()`.
4. Add the `@ts-expect-error` block, and the comment at each deliberately
   untouched flag saying why it is not a machine.
5. `make verify-fast` throughout; `make verify-full` on the final revision.

## Progress
- SourceManager: track pending fetch/removal per source; reject same-source overlaps and preserve independent actions on other sources. Owner approved this visible change. Focused browser coverage exercises both action directions and concurrent sources.

## Recall
### 2026-11-07T19:18:39+00:00 frontend: RULE-010, RULE-009, INBOX, INBOX, INBOX, INBOX, INBOX, INBOX
<!-- `harness recall --domain D --for TASK-DK0001` appends one `### ` line per domain.
     The gate (check --fail-on-seam) requires a line per touched seam domain. -->

## Artifacts
- <PR URL, migration files, ADR links>

## Claims
- kind: command_ran
  command: cd frontend && npm run check && npx vitest run
  result: pass (1156 unit tests; frontend check passed)
- kind: command_ran
  command: cd frontend && npx playwright test tests/source-action-state.e2e.ts --workers=1
  result: pass (2 tests)
- kind: command_ran
  command: make verify-full
  result: failed at Pyrefly on three errors in the unrelated untracked backend/tests/test_archive_compose.py; frontend gate steps did not run
- kind: command_ran
  command: make verify-full
  result: pass (1225 fast and 492 slow backend tests, 1157 frontend unit tests, 468 browser tests; Docker boot skipped locally). Concurrent worktree changes continued during the run.
- kind: criterion_met
  criterion: A source can have only one pending fetch or removal; different sources remain independent.
  evidence: frontend/tests/source-action-state.e2e.ts

## Blockers
- The remaining non-SourceManager work is blocked on TASK-DK0164 merging and a clean tree. The reader portion also waits for TASK-DK0030/DK0032 to close or pause.

## Terminal Status
- **Current state:** IN_PROGRESS — SourceManager step implemented and independently tested; remaining work is blocked.
- **Next action:** resume the remaining task after its blockers are resolved; rerun the full gate on the final revision before review.
- **PR:**
- **Merge commit:**

## Verification

``` bash
make verify-fast
```
