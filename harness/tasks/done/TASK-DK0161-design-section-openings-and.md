---
id: TASK-DK0161
title: "Design section openings and specialized blocks"
owner: "Dhruv Khatod"
branch: ""
base: "587a21196ed6199450bfd0361db6c31fc7642b33"        # HEAD sha at task creation; the gate diffs base..HEAD
status: DONE
subproject: "layout"        # foundation | ingestion | composition | layout | onboarding
depends_on: []        # e.g. ["TASK-041"]
created: "2026-11-07"
updated: "2026-11-11"
---

## Goal

Record the agreed section-opening and specialized-block product direction, and draft a phased implementation plan that identifies existing behavior, unresolved decisions, seam approvals, and independently testable acceptance criteria.

## Non-goals

No product code, schema migration, new source integration, Spotify implementation, live widget, accepted ADR, or change to an existing edition. This task is a design and planning artifact, not authorization to implement.

## Definition
<!-- The agent fills this at creation, before Plan, and does not start work
     until all five are answered. A task without a Definition is a request,
     not a task. -->
- **Beyond the ask:** Distinguish confirmed product decisions from proposals and open questions; identify current implementation gaps, safety and compatibility risks, and approval boundaries before sequencing work.
- **Raw material:** Owner discussion; `backend/app/core/papers.py`, `backend/app/services/compose.py`, `backend/app/services/layouts.py`, `backend/app/composition/`, `frontend/src/lib/settings/`, `frontend/src/lib/paper/layout.ts`, `docs/page-contract.md`, `docs/extension-seams.md`, and `harness/harness.toml`.
- **Method and tools:** Inspect source and relevant seam rules, record harness recalls, and write a phased plan here. Do not invent implementation contracts or user decisions.
- **Independent proof:** Verify referenced paths and the docs-only harness gate; future implementation requires executable behavior tests and owner review of the design and any required ADR.
- **Rewritten ask:** Draft a reviewable design and implementation plan for configurable section openings and specialized blocks, preserving automatic continuation and making selection, deduplication, sparse sharing, preview, compatibility, and safety explicit.

## Budget
- max_attempts: 3
- max_duration: 4h
- max_tool_calls: 50

## Exception policy
- on_verification_failure: retry_once_then_block
- on_seam_warning: recall_rules_then_continue
- on_budget_exhausted: block_with_incomplete_list

## Design

### Confirmed with the owner

- A section opening is the main configurable composition. Readers choose blocks and their arrangement; the composer generates later pages.
- Each section normally begins on a fresh page. Sharing is acceptable only when both sections are truly sparse and the openings remain coherent; do not sacrifice content or readability merely to save paper. The testable threshold remains to be designed and reviewed.
- A section's page count is a target for starting content, not permission to exclude a good long story or cut it short. Allow continuation beyond the target. Do not promise an exact total.
- Provide a useful default set of blocks, with specialized blocks or controls when the information warrants them. Reuse current looks; do not require a bespoke block for every source.
- Section sources and tags supply defaults. A block may refine them; a deliberately chosen block source can be outside the section defaults and must still work. Make that exception clear.
- Avoid accidental repetition of the same full item, not all content sharing tags or subjects. A brief or contents pointer may refer to a full story. Do not apply article identity blindly to collections or tracks.
- The section opening is the default editing view. Let readers inspect actual composition and later pages on demand; do not require page-by-page authoring.
- Do not make 24 pages a normal global product limit. Keep measured, internal resource safeguards, with a visible explanation if one prevents the requested result. No replacement numeric ceiling is approved.

### Current behavior and the gap

- `backend/app/core/papers.py` ships a front-page lead and brief rail and an implicit Latest block. `frontend/src/lib/paper/layout.ts` and `backend/app/composition/looks.py` provide Automatic, Story, Brief, Headlines, List with pictures, Covers, Calendar, and Contents.
- `backend/app/services/compose.py` selects a section pool, then assigns to blocks; source selection generally narrows this pool. Full-item claiming, canonical URL checks and teaser exceptions already exist but need end-to-end tests for placement failures and the new explicit-source path.
- `frontend/src/lib/settings/SettingsSurface.svelte` edits and reorders existing blocks; the inspected surface does not add or remove blocks or expose ordinary block-source narrowing. A new section clones the implicit-block Latest template.
- Blocks currently flow; they are not guaranteed opening-page slots. Sections may share a sheet, and fixed allowances constrain new starts rather than physical continuation pages. `EDITION_PAGES_MAX` also constrains layout validation and actual composition.
- The preview already has Today, Fullest, and Sketch modes; its saved-layout comparison is not necessarily a historical printed edition. `frontend/src/lib/settings/preview.ts` and `DrawnPreview.svelte` are the starting point.

### Proposed design, not yet an implementation contract

1. Separate selection from presentation: section defaults supply an eligible pool; blocks inherit or narrow it, or explicitly select a source outside it. Specify access control, precedence, item eligibility, source types, and traceable reasons before changing selection. A section's ordinary unassigned pool must not be lost solely because an opening block is full.
2. Treat Story, Brief, Headlines, pictured lists, Covers, and Calendar as existing reusable looks. Contents is a specialized reference block with post-layout pointers. A source-specific panel can add typed options only when its supported data and rendering require them. Start with the simplest core-owned contract; plugin-supplied renderers are not approved.
3. An opening arrangement is a bounded intent, not pixel-perfect coordinates. Define slot priorities, minimum viable geometry, empty/missing sources, incompatible looks, and the fallback when a long lead or panel cannot coexist. Carry excess eligible items to later pages according to the section target and overflow policy; distinguish an unfinished story from an unstarted item.
4. Share a sheet only when both sections' opening content is sparse, both headings and opening units fit without splitting or compression, and no selected opening content is displaced. Develop measurable criteria and fixture examples; if they fail or are uncertain, start a new page. Do not infer a numeric threshold from this text.
5. Claim full items only after actual placement is known; reserve a deterministic conflict strategy so overlapping sections do not both print them, and release/reconsider items that fail to place. Retain references to printed stories. Treat identity and repetition separately for articles, collections, and tracks; specify same-URL and missing-URL behavior.
6. Preview the opening arrangement by default with clear sample-content labels; allow a real-content view and optional later-page inspection, including continuation, unprinted items, empty blocks, and reason codes. Reuse the real composer and its metrics. Do not label a fresh saved-layout compose as a historical printed edition.
7. Replace the small product-facing global cap only after measuring representative and pathological composes. Plan input, time, memory/output, and preview safeguards; define cancellation and a clear, structured, visible failure/partial-result policy. Never silently drop a section or cut a story.

### Open decisions and approval gates

- What precise opening-slot guarantees and sparse-sharing thresholds are achievable without displacing content? Validate with representative fixtures and owner review.
- How should conflicting explicit placements, repeated collection panels, empty sections, and section reordering resolve? Decide before implementing selection and deduplication changes.
- Where do unfinished stories continue relative to later sections, and where do extra unstarted items go? Specify separately for each overflow policy.
- Decide snapshot versus live playback, permissions, source API, cover-art rights, availability, and configuration for Spotify in a separate integration decision. No Spotify integration or player is promised by this plan.
- Decide resource bounds from measurement, and whether they produce a failed preview, partial edition, or another explicitly communicated outcome. Preserve existing editions and explain all limitations.
- Changes to core look/page contracts and layout/rendering may require an ADR and a new page-contract unit; check `docs/extension-seams.md`, `docs/layout-and-rendering.md`, and exact `harness/harness.toml` paths per slice. Reserved `spec` seams require an accepted ADR and human review before code. Do not introduce plugin-supplied renderers under this plan.

## Plan

1. **Approve the specification.** Review this design with the owner. Resolve the open decisions above with examples; assess the exact affected seams and prepare any required ADR before implementation. Treat the confirmed choices as constraints, not approval of unconfirmed algorithms.
2. **Baseline and contract tests.** Add representative fixtures for article lead + rail, Contents pointers, sparse/dense section pairs, long continuations, duplicate items across sections, missing sources, and existing schema-3/default layouts. Assert deterministic placements, structured reasons, user scoping, and historical-edition immutability. Identify current failures before changing behavior.
3. **Selection and identity slice.** Define typed inherited, narrowed, and explicitly sourced block selection and validate it end to end in `backend/app/services/layouts.py`, `backend/app/services/compose.py`, and relevant composition tests. Cover overlapping pools, canonical IDs and absent URLs, explicit assignment, teasers, and items selected but not placed. Preserve old saved layouts; document any migration and its rollback.
4. **Opening and pagination slice.** Extend the core layout/placement path in `backend/app/composition/` only after the contract and seam review. Implement and test opening slots, sparse-page sharing, length targets and story continuation, plus independently checkable page-contract bounds. Cover no-fit, empty, giant item, and section-order changes; preserve stored placements for old editions.
5. **Settings and preview slice.** Add authoring of blocks and clear inherited/explicit selection in `frontend/src/lib/settings/` and `frontend/src/lib/paper/layout.ts`. Build opening-first editing on the real composer; retain accessible inspection of later pages, keyboard operation, loading/error states, and truthful sample/actual labels. Cover server validation and save/reload, responsive behavior, keyboard use, and Playwright flows.
6. **Safety and migration slice.** Profile representative long papers and pathological inputs before replacing the global limit in `backend/app/composition/page_bounds.py` and all consumers. Test cancellation, resource safeguards, explicit user-visible failure, and old layouts/editions. Validate operational limits at the boundary rather than relying on a hidden normal-case cap.
7. **Specialized example, separately approved.** Use existing Contents as the first specialized contract test. Design a Spotify snapshot or player separately, including source permissions, capability boundaries and failure behavior, before adding an integration. Do not block the generic work on Spotify.
8. **Verification per slice.** Run targeted red/green tests, then the required final-revision gate: `make verify-fast` for backend-only work, `make verify-full` for frontend, e2e, OpenAPI or Docker changes. Follow ADR/doc triggers, record evidence, and obtain owner review. Do not claim usability or performance without observation and measurements.

## Progress
- 2026-11-07: Recorded the owner's confirmed product direction, reviewed existing blocks and composer, and drafted the design and phased plan.
- Owner approved this planning task and its direction. Open implementation decisions and applicable seam approvals remain; this approval does not resolve them.

## Recall
### 2026-11-07T01:35:07+00:00 layout: INBOX, INBOX, INBOX, INBOX, INBOX
### 2026-11-07T01:35:07+00:00 composition: RULE-006, INBOX, INBOX, INBOX, INBOX
<!-- `harness recall --domain D --for TASK-DK0001` appends one `### ` line per domain.
     The gate (check --fail-on-seam) requires a line per touched seam domain. -->

## Artifacts
- `harness/tasks/active/TASK-DK0161-design-section-openings-and.md` — design and phased plan.

## Claims
- kind: criterion_met
  criterion: Draft a design and phased implementation plan that separates agreed direction from unresolved decisions.
  evidence: This task's Design and Plan sections.

## Blockers
- Implementation is not authorized by this planning task; unresolved design decisions and applicable seam approvals remain.

## Terminal Status
- **Current state:** Owner approved the design and planning task; see task status for gate result.
- **Next action:** Resolve open implementation decisions and applicable seam approvals before the relevant implementation slices.
- **PR:** none
- **Merge commit:** none

## Verification

Docs-only gate: `uv run harness/bin/harness.py task update TASK-DK0161 --status READY_FOR_REVIEW --docs-only`.
- **PR:** https://github.com/dkhatod/thedailytea/pull/101
