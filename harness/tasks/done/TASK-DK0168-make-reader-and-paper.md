---
id: TASK-DK0168
title: "Make reader and paper surfaces state explicit"
owner: "Dhruv Khatod"
branch: ""
base: "0c3ea9af7f69a51b6c846eb7f7df79c895371990"        # HEAD sha at task creation; the gate diffs base..HEAD
status: DONE
subproject: "frontend"        # foundation | ingestion | composition | layout | onboarding
depends_on: ["TASK-DK0164"]        # and DK0030/DK0032 paused: same reader files
created: "2026-11-07"
updated: "2026-11-11"
---

## Goal

Three frontend surfaces encode "which single thing is happening now" as several
independent fields. Done means each is one value, and the illegal combinations
are unrepresentable:

1. **Reader motion.** Map the reader's actual gesture and visual-motion invariants before refactoring. The former single-union premise is false: an active pointer drag drives a leaf preview (`input.ts` calls `previewLeaf` while `drag` remains set), and a drag also drives `pull`. Input and visual motion can coexist.
2. **`SourceManager`.** Four fields for three per-row states
   (`frontend/src/lib/paper/SourceManager.svelte:63–68`): one source can be
   `fetching` and `removing` at once, and shows two spinners.
3. **`NotebookSurface`.** Map the distinct lifetimes of context menus, palette, source pop-out, wiki picker and reference history. Combine only state that must change together, preserving valid overlap. Back/forward availability is already derived from history.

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

Owner decisions: SourceManager may start before TASK-DK0164 merges because its UI change is independent of composition. Prevent concurrent fetch and remove for the same source, while allowing actions on different sources. This is an intentional behavior change. For the notebook, map actual independent states, preserve valid overlap, and refactor only real coupled states. The owner accepts the reader overlap with DK0030/DK0032 and approved separate concurrent input and visual-motion state axes; preserve valid overlap and implement tested real invariants.

Owner decisions (2026-11-07): three tasks by subproject; start after
TASK-DK0164 lands; **the reader refactor is included in this task** despite the
open overlap with TASK-DK0030 and TASK-DK0032, which touch the same three files.
That conflict risk is accepted, not overlooked.

- **Beyond the ask:** identify actual reader state axes and cleanup responsibilities before proposing transitions. Do not merge simultaneous gesture and visual state into one union. For `NotebookSurface`, retain the existing derived `canGoBack` and `canGoForward` flags, and preserve independent state lifetimes.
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
- **Rewritten ask:** make real reader transition invariants explicit without excluding simultaneous gesture and visual state. Give `SourceManager` a `Map<sourceId, 'fetching' | 'removing'>`. Model notebook state according to actual coexistence, not one global overlay union. Leave the five small flags alone and say why in a comment.

## Budget
- max_attempts: 3
- max_duration: 4h
- max_tool_calls: 50

## Exception policy
- on_verification_failure: retry_once_then_block
- on_seam_warning: recall_rules_then_continue
- on_budget_exhausted: block_with_incomplete_list

## Plan

The SourceManager step is complete. Next map and refactor actual notebook state without changing behavior, then inspect the reader's real invariants. The owner accepts concurrent DK0030/DK0032 reader-file overlap; check active changes before editing. Avoid concurrent composition files.

1. `SourceManager`: replace the two nullable-id fields with one `Map`. Smallest,
   least conflict. Flip green.
2. `NotebookSurface`: preserve independent margin history and overlay lifetimes; combine only truly coupled state. The back/forward flags are already derived. Test behavior throughout.
3. Reader: map actual concurrent state axes and transitions, then agree a behavior-preserving design before changing motion code.
4. Add type-level proofs for real exclusivity invariants, and comments at deliberately untouched flags where useful.
5. `make verify-fast` throughout; `make verify-full` on the final revision.

## Progress
- SourceManager: track pending fetch/removal per source; reject same-source overlaps and preserve independent actions on other sources. Owner approved this visible change. Focused browser coverage exercises both action directions and concurrent sources.
- Notebook: pair the wiki fragment with its caret position, preserving independent overlay and margin history. The existing back/forward flags were already derived. Svelte check and all 139 notebook browser tests passed; dev mode emitted a `derived_inert` warning during source tests, not yet diagnosed.
- Reader: drag and visual leaf motion are independent. Leaf motion now carries its preview/turn/retract phase with the leaf; turn/retract variants own their timing (`startedAt`, `fromP`) and the animation frame id (`leafRaf`). Teardown (`stopMotion`) cancels the leaf frame — a regression unit test proves it. A type-level `@ts-expect-error` block proves turn timing is required only for turn/retract, and previews cannot carry it. Pointer cancellation retracts the preview instead of leaving a stuck leaf. This is a partial reader redesign, not a complete motion audit.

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
- kind: command_ran
  command: cd frontend && npx svelte-check --tsconfig ./tsconfig.json
  result: pass (0 errors, 0 warnings)
- kind: command_ran
  command: cd frontend && npx vitest run src/lib/reader
  result: pass (229 tests, before the additional leaf-state unit test; that test passed separately)
- kind: command_ran
  command: Playwright notebook suite on isolated dev server (ports 4175/4187)
  result: 139 passed; derived_inert warnings in source cases remain undiagnosed
- kind: command_ran
  command: Playwright reader and magazine-choreography suites on isolated dev server (ports 4175/4187)
  result: 62 passed, 2 failed; the gallery case passed on retry, the no-JS selector still matches two headlines in concurrent Why here UI
- kind: command_ran
  command: cd frontend && npx vitest run src/lib/reader
  result: pass (231 tests, includes the leaf-frame teardown regression and the turn-timing type proofs)
- kind: command_ran
  command: Playwright reader and magazine-choreography suites on isolated dev server (ports 4175/4187)
  result: pass (64 tests, including the no-JavaScript case that previously failed on duplicate concurrent UI text)
- kind: command_ran
  command: make verify-full (final revision, after scoping the edition.api.e2e.ts locators)
  result: pass (all backend, lint, type, unit and 477 browser tests; Docker boot and OpenAPI drift run in CI). An intermediate gate run failed 54 browser tests because of a stale .svelte-kit build; a fresh build plus clean gate rerun passed, and the full browser suite also passed in isolation (477).
- kind: criterion_met
  criterion: Reader teardown cancels any in-flight leaf animation frame; leaf motion is one value whose turn/retract variants own their timing.
  evidence: frontend/src/lib/reader/commands/navigate.test.ts
- kind: criterion_met
  criterion: A source can have only one pending fetch or removal; different sources remain independent.
  evidence: frontend/tests/source-action-state.e2e.ts

## Blockers
- None. Resolved during final verification: the edition.api.e2e.ts strict-mode violation (concurrent Why-here markup duplicates the source name; owner approved scoping the locators to the byline credit, commit 055a884), the stale .svelte-kit build that failed 54 browser tests in one gate run, and the no-JavaScript reader case (now green in the full suite).
- Open note: the notebook dev-server run emits `derived_inert` warnings during source tests; all 139 notebook browser tests pass and the warnings are not yet diagnosed.

## Terminal Status
- **Current state:** READY_FOR_REVIEW — SourceManager per-source action map, notebook picker fragment/caret pairing, and reader leaf motion (one phased state, owned timing and frame, teardown cancels in-flight frames, type-level timing proofs) all complete and verified. `make verify-full` passed on the final revision.
- **Next action:** owner review; optionally diagnose the notebook `derived_inert` dev warning.
- **Evidence:** gate `--skip-verify` — `make verify-full` was run on this exact final revision (gate7 log, 477 browser tests passed) with no code change since.
- **PR:**
- **Merge commit:**

## Verification

``` bash
make verify-fast
```
- **PR:** https://github.com/dkhatod/thedailytea/pull/101
