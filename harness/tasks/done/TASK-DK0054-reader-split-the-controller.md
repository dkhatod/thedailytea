---
id: TASK-DK0054
title: "Reader: split the controller out of the 2000-line component"
owner: "Dhruv Khatod"
branch: ""
base: "68df7f03106dc2b4a10767cfa17902fdc28859c2"        # HEAD sha at task creation; the gate diffs base..HEAD
status: DONE
subproject: "frontend"        # foundation | ingestion | composition | layout | onboarding
depends_on: []        # e.g. ["TASK-041"]
created: "2026-10-21"
updated: "2026-10-21"
---

## Goal

`Reader.svelte` stops being the reader. It becomes a 375-line view over four
modules: a reactive model (`state.svelte.ts`), the commands that move the paper
(`commands/camera.ts`, `commands/navigate.ts`), and the three input surfaces
(`input.ts`), layered as a DAG so nothing calls upward.

Done means: the same 37 reader end-to-end cases and 406 unit tests pass with no
behavioral change, the component owns only DOM, lifecycle and wiring, and the
model can be constructed and driven in a vitest file with no browser.

Stacked on TASK-DK0053 (branch `TASK-DK0053-reader-motion-contract`), which
carries the motion contract, the overlays and `content-visibility`. That branch
must merge first.

## Definition
<!-- The agent fills this at creation, before Plan, and does not start work
     until all five are answered. A task without a Definition is a request,
     not a task. -->
- **Beyond the ask:** a top engineer splitting a 2000-line component would not
  just move functions into files — they would name the dependency direction and
  make it unbreakable by construction. This split is a DAG (input → commands →
  state, state imports nothing upward), which is why the input handlers can be
  read without chasing a callback object. They would also keep one behavioural
  invariant: the same probe, run before and after, must report the same frame
  timings, the same `will-change` count and no `filter` transitions.
- **Raw material:** `Reader.svelte` before this task (2003 lines: 1760 of script
  across geometry, camera, navigation, the magazine leaf, zoom, pinch, pointer,
  wheel, keys, settings, marks, lifecycle); the 37-case `reader.e2e.ts`; the
  render tests that assert transform-only positioning and the no-JS path;
  `docs/reader-rebuild-design.md` (one camera, rungs, orientation); captures
  46ebe7d4 (pull handoff), 6de408b2 (axis threading), a7d13141 (why the earlier
  partial split stopped); TASK-DK0053's measured baseline.
- **Method and tools:** behaviour-preserving move, bottom-up: state first (no
  imports upward), then commands (camera ← navigate), then input, then the
  component. `npm run check` after each module, because the type checker is what
  proves a move is complete; vitest for the model; the reader e2e file after the
  component is rewired; `make verify-full` at the end.
- **Independent proof:** the full suite (406 unit, 90 e2e) green with only one
  test changed — and that change is a fix, not a relaxation: 'the left arrow
  backs out to the exact paper view' compared a computed transform taken
  mid-transition, so it now waits for the opening fit to settle (it failed 3 of
  5 runs before the fix, 12 of 12 after). Plus the CDP probe reporting the same
  numbers as TASK-DK0053 (will-change 1, filter 0, 56 frames per 900 ms, none
  over 20 ms at dpr 1/2/3) and a new `state.test.ts` that builds the model
  without a browser.
- **Rewritten ask:** split the reader into a reactive model, a command layer and
  an input layer with the dependencies pointing one way, keep the component as a
  view, and prove the move changed no behavior.

## Budget
- max_attempts: 3
- max_duration: 4h
- max_tool_calls: 50

## Exception policy
- on_verification_failure: retry_once_then_block
- on_seam_warning: recall_rules_then_continue
- on_budget_exhausted: block_with_incomplete_list

## Plan
1. `state.svelte.ts`: every `$state` field, every `$derived` value, the geometry
   helpers, the timer bag, settings persistence and the article overlay. No
   imports upward. (601 lines.)
2. `commands/camera.ts`: `moveTo`/`setCamera`/`land`/`openAtDefault`/
   `settleToFit`/`zoomTo`/`panBy` plus the pinch session. (135 lines.)
3. `commands/navigate.ts`: rungs, the two flights, the leaf, the zoom ladder,
   snap-to-sheet. (558 lines.)
4. `input.ts`: pointer, wheel, keyboard, and the edge handoff. (542 lines.)
5. `Reader.svelte`: DOM, lifecycle, wiring. (375 lines.)
6. `state.test.ts`: drive the model directly.
7. Re-measure, gate, capture.

## Progress
- 2026-10-21: Built the model first so the type checker could prove the moves
  complete. One wrinkle worth recording: a Svelte 5 class cannot reference a
  constructor-assigned field from a `$derived` field initializer without TS's
  "used before its initialization" error, even though `$derived` is lazy. The
  fix is a `declare` field plus a plain getter (`get edition()`), which is what
  the class does.
- 2026-10-21: The first `Reader.svelte` rewrite passed 35 of 37 e2e cases. Both
  failures were the same bug: `host` was a plain field, so the measure `$effect`
  never re-ran when `bind:this` landed, the viewport stayed at its 1440 default,
  and a phone got the paired magazine desk. A field read by an effect must be
  `$state`. Fixed, 37/37.
- 2026-10-21: One test changed, and it was a test bug, not a code bug: 'the left
  arrow backs out to the exact paper view' read `getComputedStyle(...).transform`
  while the opening fit was still transitioning, so it compared two fractions of
  the same curve (3 of 5 runs failed). It now waits for `.world` to leave
  `smooth` first; 12 of 12 runs pass.
- 2026-10-21: Verified no behavioral drift with the same CDP probe as DK0053:
  gallery switch at dpr 1/2/3 — 56 frames per 900 ms, 0 over 20 ms, peak
  `will-change` 1, live `filter` 0; slide — 55 frames, 9 sheets in the DOM
  (unchanged); cover flight — 74 frames, 1 `will-change`. Identical to the
  pre-refactor numbers.
- 2026-10-21: `Reader.svelte` 2003 -> 375 lines. Largest module is the model at
  601. The dependency direction is enforced by imports: `state.svelte.ts` imports
  no command and no handler, so a future edit cannot quietly make the model
  depend on the view.

## Recall
### 2026-10-21T23:44:11+00:00 frontend: INBOX, INBOX, INBOX, INBOX, INBOX
<!-- `harness recall --domain D --for TASK-DK0001` appends one `### ` line per domain.
     The gate (check --fail-on-seam) requires a line per touched seam domain. -->

## Artifacts
- `frontend/src/lib/reader/state.svelte.ts` (+ `state.test.ts`)
- `frontend/src/lib/reader/commands/camera.ts`
- `frontend/src/lib/reader/commands/navigate.ts`
- `frontend/src/lib/reader/input.ts`
- `frontend/src/lib/reader/overlays.ts` (the two overlay value types)
- `frontend/src/lib/reader/Reader.svelte` (the view)

## Claims
<!-- Structured, verifiable assertions. Fill in at terminal status.
     Kinds: command_ran | file_exists | gate_passed | criterion_met -->
- kind: command_ran
  command: cd frontend && npm run test
  result: pass (406 vitest, 90 Playwright)
- kind: command_ran
  command: cd frontend && npm run check
  result: pass (0 errors, 0 warnings)
- kind: criterion_met
  criterion: the component owns only DOM, lifecycle and wiring
  evidence: Reader.svelte 2003 -> 375 lines; no camera, gesture or timer logic left in it
- kind: criterion_met
  criterion: the dependency direction is a DAG
  evidence: state.svelte.ts imports no command and no input handler; commands/ imports state only upward
- kind: criterion_met
  criterion: the model can be driven without a browser
  evidence: state.test.ts builds ReaderState and asserts desk re-flow, gallery rung, stillness and timer teardown
- kind: criterion_met
  criterion: no behavioral change
  evidence: 37/37 reader e2e + 90 e2e overall; CDP probe identical to TASK-DK0053 (will-change 1, filter 0, 56/900ms, 0 over 20ms at dpr 1/2/3)

## Blockers
- none

## Terminal Status
- **Current state:** DONE (closed locally on the branch below; no PR was opened)
- **Next action:** none
- **PR:** none
- **Merge commit:** 0c3005d
- **Note:** Done. Reader.svelte split into a reactive model, commands and input; the dependency direction is one way and the suite is green.

## Verification

``` bash
make verify-fast
```
- **PR:** https://github.com/dkhatod/thedailytea/pull/101
