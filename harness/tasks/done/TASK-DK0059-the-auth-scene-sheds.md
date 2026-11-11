---
id: TASK-DK0059
title: "The auth scene sheds its monolith"
owner: "Dhruv Khatod"
branch: ""
base: "68df7f03106dc2b4a10767cfa17902fdc28859c2"        # HEAD sha at task creation; the gate diffs base..HEAD
status: DONE
branch: "TASK-DK0059-auth-scene-sheds"
subproject: "frontend"        # foundation | ingestion | composition | layout | onboarding
depends_on: []        # e.g. ["TASK-041"]
created: "2026-10-22"
updated: "2026-10-22"
---

## Goal

`frontend/src/lib/auth/AuthScene.svelte` (1,375 lines) is split into focused
parts with the DOM contract preserved (same elements, attributes, and
structure): the decorative backdrop moves to `DemoPaper.svelte`, the repeated
field markup collapses into a Svelte 5 snippet, and the timezone list logic
moves to a unit-tested `zones.ts` helper. The existing render test suite
passes unmodified. Sole known DOM difference: the login-mode username label
class gains a trailing space (`class="field "` vs `class="field"`) —
semantically inert per HTML attribute parsing, invisible to tests.

## Non-goals

- No visual changes: `docs/mockups/login/login-final.html` is the locked
  design; this is a structural refactor only.
- No changes to `light.ts`, `shaders.ts`, the `/login` and `/register`
  routes, or the server-side auth logic.
- No new dependencies, no e2e assertion changes.

## Definition
- **Beyond the ask:** The user asked to split the monolith. A top professional
  also (1) keeps behavior strictly — SSR DOM output, a11y contract,
  progressive enhancement, and the existing render/e2e tests pass
  unmodified; (2) preserves the always-in-DOM hidden note that makes the
  marginalia error transition work; (3) closes the real coverage gap the
  render test cannot reach: the detected-timezone-not-in-platform-list
  branch — the render test fakes the *platform* list only, so `zones.ts`
  gets a unit test that can also exercise a detected zone; (4) leaves the
  exemplary `light.ts` pure/client split untouched.
- **Raw material:** `frontend/src/lib/auth/AuthScene.svelte` (1,375 lines),
  its render contract in `AuthScene.render.test.ts`, the locked visual
  contract in `docs/mockups/login/login-final.html`, and Law 6 / Lean
  (`docs/ARCHITECTURE.md` §1).
- **Method and tools:** behavior-preserving extraction. First `DemoPaper`
  (template + scoped CSS move), then field duplication via a Svelte 5
  snippet (snippets stay in the component's style scope, so no `:global`
  needed), then TDD on `zones.ts` (write the test, move the logic). Verify
  with the svelte MCP autofixer, svelte-check, vitest render tests, and
  `make verify-fast`.
- **Independent proof:** (1) `AuthScene.render.test.ts` passes unmodified —
  the SSR DOM contract is unchanged; (2) new `zones.test.ts` proves the
  UTC dedupe guard against both old-ICU (no UTC) and new-ICU (UTC present)
  zone lists, including a detected zone absent from the list;
  (3) svelte-check and svelte autofixer report no new issues;
  (4) `git diff --stat` shows the change is moves and a small helper, not
  new behavior.
- **Rewritten ask:** Split `AuthScene.svelte` into `DemoPaper.svelte`, a
  field snippet, and a unit-tested `zones.ts`, keeping the DOM contract
  covered by the existing tests unchanged, with the detected-zone guard
  branch tested where the render fake cannot reach.

## Budget
- max_attempts: 3
- max_duration: 4h
- max_tool_calls: 50

## Exception policy
- on_verification_failure: retry_once_then_block
- on_seam_warning: recall_rules_then_continue
- on_budget_exhausted: block_with_incomplete_list

## Plan
1. Branch `TASK-DK0059-auth-scene-sheds` off the current HEAD.
2. `zones.ts`: write `zones.test.ts` first (old-ICU list, new-ICU list,
   detected-zone-not-in-list), then move the `known`/`zones` logic from the
   component into the helper.
3. Extract `DemoPaper.svelte`: paper-texture, vignette, demo paper, coffee
   ring; prop `editionDate`; scoped CSS moves with it. `#wobble`/brand-mark
   defs stay in AuthScene (used by card + ring across components).
4. Collapse the five field labels into an `{#snippet authField(...)}` with
   the control as the snippet's children; keep the hidden always-in-DOM
   note element per field.
5. Add one-line comments on the two `$effect` guards (why `form.values`
   suppresses them).
6. svelte autofixer + svelte-check + vitest render tests, then gate with
   `make verify-fast` via `harness task update --status READY_FOR_REVIEW`.

## Progress
- 2026-10-22: Branch created. `zones.test.ts` written first (4 cases incl.
  detected-zone-not-in-list), `zones.ts` helper extracted, test green.
- 2026-10-22: `DemoPaper.svelte` extracted (backdrop, grain, vignette,
  coffee ring + scoped CSS, `editionDate` prop). `#wobble`/brand defs stay
  in AuthScene.
- 2026-10-22: Form fields collapsed to `authField`/control snippets.
  svelte-check 4.7.6 rejects a *call* of a parameterized snippet in a
  `Snippet`-typed param position (probe-verified); controls are passed as
  unparameterized references and read `register` directly.
- 2026-10-22: Moved CSS deleted from AuthScene; `known`-per-instance
  correction: the render test's `Intl` fake *does* reach the component,
  so it stays unmodified (the earlier "weak test" reading was wrong).
  svelte-check 0/0, unit 417/417.

## Recall
### 2026-10-22T01:29:47+00:00 frontend: INBOX, INBOX, INBOX, INBOX, INBOX
<!-- `harness recall --domain D --for TASK-DK0001` appends one `### ` line per domain.
     The gate (check --fail-on-seam) requires a line per touched seam domain. -->

## Artifacts
- `frontend/src/lib/auth/DemoPaper.svelte` — decorative backdrop (demo paper, grain, vignette, coffee ring) with its scoped CSS; prop `editionDate`.
- `frontend/src/lib/auth/zones.ts` + `zones.test.ts` — UTC-dedupe/detected-zone guard, 4 unit cases.
- `frontend/src/lib/auth/AuthScene.svelte` — 1,375 → 836 lines; field snippet set + `FieldName` typing; dead demo CSS removed.

## Claims
- kind: command_ran
  command: make verify-fast
  result: pass (664 backend tests, svelte-check 0 errors 0 warnings, ruff/pyrefly/import-linter/fast suites)
- kind: command_ran
  command: npm run test:unit -- --run (frontend)
  result: pass (417/417; AuthScene.render.test.ts unmodified, zones.test.ts 4/4)
- kind: file_exists
  path: frontend/src/lib/auth/DemoPaper.svelte
- kind: file_exists
  path: frontend/src/lib/auth/zones.ts
- kind: criterion_met
  criterion: DOM contract preserved — SSR render, a11y, progressive enhancement unchanged
  evidence: AuthScene.render.test.ts passes unmodified; sole DOM delta is a trailing space in the login username label class (semantically inert)
- kind: criterion_met
  criterion: decorative backdrop extracted; field markup de-duplicated; timezone logic unit-tested
  evidence: git diff --stat frontend/src/lib/auth/AuthScene.svelte (−731 lines); zones.test.ts green

## Blockers
- none

## Terminal Status
- **Current state:** READY_FOR_REVIEW — refactor complete and verified
  (svelte-check 0/0, 417/417 unit tests, make verify-fast green). Changes
  are in the working tree, not yet committed: this tree also carries
  uncommitted work from other in-flight tasks, so committing is left to
  the PR flow rather than mixing tasks.
- **Next action:** user requests the PR flow (commit auth files, gate,
  `gh pr create`, `task done --pr`).
- **PR:** https://github.com/dkhatod/thedailytea/pull/56
- **Merge commit:** —

## Verification

``` bash
make verify-fast
```
- **PR:** https://github.com/dkhatod/thedailytea/pull/101
