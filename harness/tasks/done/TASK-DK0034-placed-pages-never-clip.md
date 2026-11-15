---
id: TASK-DK0034
title: "Placed pages never clip text or crop previews"
owner: "Dhruv Khatod"
branch: "feat/reader-shell" # existing dirty workspace; isolate this task before PR
base: "178fa06b32fbd97a4b73dc362a5fe6ef3d686e48"        # HEAD sha at task creation; the gate diffs base..HEAD
status: ABANDONED
subproject: "composition"        # foundation | ingestion | composition | layout | onboarding
depends_on: []        # e.g. ["TASK-041"]
created: "2026-10-20"
updated: "2026-10-20"
---

## Goal

New editions place every body block once with bounded, uncropped previews; no
part overflows into another story. Keep historical editions frozen. A1 prints
its reserved furniture instead of leaving a nameless gap.

## Non-goals

No source cleanup, video embeds, editorial scoring or retroactive repairs.

## Definition
- **Beyond the ask:** guard historical placed editions by version and verify
  geometry against real Chromium bounds, not a CSS-only screenshot.
- **Raw material:** `harness-local/tmp/brokenarticle.png` (A6); the live RSS
  entry `https://www.blackbirdspyplane.com/p/on-having-zero-motion`; current
  `backend/app/composition/layout.py` (text-only indices/rows),
  `frontend/src/lib/layout/page.ts`, `frontend/src/lib/reader/PlacedSheet.svelte`,
  `frontend/src/lib/renderers/{Media,Blocks}.svelte`, `docs/composer-design.md`
  §§8,11–12, and approved `docs/uncropped-paper-design.md` and ADR-0016.
- **Method and tools:** TDD on mixed body blocks and media height, API version
  pin and legacy coverage, Svelte autofixer, then browser bounds on recomposed
  pages; keep the current dirty reader changes intact.
- **Independent proof:** a synthetic A6 fixture shows exact block coverage,
  stable legacy ranges and no overlapping DOM bounds in Chromium; `make
  verify-fast` and `make verify-full` pass, or blockers are recorded.
- **Rewritten ask:** stop newly composed stories and previews from clipping or
  painting over neighbors, without rewriting old editions.

## Budget
- max_attempts: 3
- max_duration: 4h
- max_tool_calls: 50

## Exception policy
- on_verification_failure: retry_once_then_block
- on_seam_warning: recall_rules_then_continue
- on_budget_exhausted: block_with_incomplete_list

## Plan
1. Reproduce split-index and media-height mismatch in isolated tests.
2. Align stored block ranges and rendering/measurement; version the read contract.
3. Confirm A6-style paper in browser, run gates and record remaining gaps.

## Progress
- 2026-10-20: Owner approved the design, small uncropped page previews and new-editions-only behavior. This workspace already contains unrelated reader changes; do not stage or overwrite them.

## Recall
### 2026-10-20T19:00:26+00:00 composition: INBOX, INBOX, INBOX, INBOX, INBOX
### 2026-10-20T19:00:26+00:00 rendering: none
### 2026-10-20T19:00:26+00:00 api: INBOX, INBOX, INBOX, INBOX
<!-- `harness recall --domain D --for TASK-DK0001` appends one `### ` line per domain.
     The gate (check --fail-on-seam) requires a line per touched seam domain. -->

## Artifacts
- `docs/uncropped-paper-design.md`, proposed `docs/adr/0016-measured-uncropped-paper-placements.md`
- `backend/app/composition/layout.py`, `backend/app/services/compose.py`, `backend/app/composition/pipeline.py`
- `frontend/src/lib/layout/page.ts`, `frontend/src/lib/reader/PlacedSheet.svelte`,
  `frontend/src/lib/renderers/{Blocks,Media}.svelte`
- `backend/tests/test_layout_split.py`, `backend/tests/test_compose_service.py`,
  `frontend/src/lib/renderers/{blocks,media}.render.test.ts`

## Claims
- `make verify-full`: passed, 665 backend tests, 323 Vitest tests, 63 Playwright tests.
- The owner-confirmed Supabase database was upgraded from revision 0007 to
  0010 using `scripts/migrate.py`; `--check` reported head 0010.
- An A6-like real composed edition has NOT yet been bound-checked in Chromium;
  the hand-written reader fixture cannot prove newly composed geometry.

## Blockers
- The current `DATABASE_DIRECT_URL` points to a transaction pooler on port
  6543, which cannot guard future migrations with an advisory lock. Do not run
  another cloud migration via that URL without a direct/session-mode endpoint.
- No browser bounding-box proof for a freshly composed mixed-media edition and
  no broken-image placeholder proof yet. Keep this task IN_PROGRESS.
- Existing unrelated dirty reader files share this branch; isolate the task
  before committing or opening a PR.

## Terminal Status
- **Current state:** IN_PROGRESS — code and gates pass; visual acceptance is outstanding.
- **Next action:** compose an A6-like edition and assert part/cell/image bounds
  in Chromium, then confirm broken-image behavior; re-run full gate.
- **PR:**
- **Merge commit:**

## Verification

``` bash
make verify-fast
```

## Abandoned
Abandoned 2026-11-15: expired composition direction (docs/README.md).
