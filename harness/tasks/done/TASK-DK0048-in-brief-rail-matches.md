---
id: TASK-DK0048
title: "In Brief rail matches the front page mockup: furniture, 13px content-sized entries"
owner: "Dhruv Khatod"
branch: "feat/reader-shell"
base: "bfcf412a0418ba2f7c3110d52284241ae5ab9927"        # HEAD sha at task creation; the gate diffs base..HEAD
status: DONE
subproject: ""        # foundation | ingestion | composition | layout | onboarding
depends_on: []        # e.g. ["TASK-041"]
created: "2026-10-21"
updated: "2026-10-31"
---

## Goal

The front page's In Brief rail matches the mockup
(`docs/mockups/reader/newspaper-front-page.html`) in structure *and* presence:
a two-row "In Brief" block header above the first brief, a micro source line
under each brief's body, faint separators, and — per the user's 2026-10-21
reversal of the structure-only direction, recorded in
`docs/in-brief-rail-design.md` — the brief role moves from 17 px to the 13 px
ladder step and entries pack by content (4-line body clip, tight drawn
leading, charged at exactly what prints, italic body backed by a shipped
italic metrics table). The composer, the contract, the
checker, the docs, and the renderer move together.

## Non-goals

- No change to lead, story, deck, pull-quote, or section-band type. The
  pull-quote measurement is decoupled from the brief key so it cannot drift.
- No lead plate aspect, masthead, or section-band change; A2 is untouched.
- No new reason codes or rankers.

## Definition
<!-- The agent fills this at creation, before Plan, and does not start work
     until all five are answered. A task without a Definition is a request,
     not a task. -->
- **Beyond the ask:** (1) Backward compatibility: editions composed before this
  change carry no `display.label`/`display.brief.source`, so the renderer must
  key every new draw on stored values and leave old pages pixel-identical.
  (2) The label may not collide with other section furniture: a band or
  shared-sheet label can replace it only when the brief opens that section.
  A group after a lead, and a group spilling to another sheet, still names
  itself above its first entry. (3) `BRIEF_ROWS_MAX`, the checker,
  `docs/page-contract.md` and the corpus replay must move together, or the
  contract silently drifts. (4) Builder-check findings: the row model counts
  one row per text line, so compactness comes from the 4-line clip plus tight
  drawn leading, not the type size alone; the frontend's static `ROLES` map and
  `CONTRACT.typePx` must move with the backend `ROLE_TYPE_PX`; the pull-quote
  measurement reads `ROLE_TYPE_PX["brief"]` and must be decoupled to an
  explicit body-step constant.
- **Raw material:** the mockup's rail markup (`.brief`, `.src`, the "In
  Brief" `h3`); `docs/page-contract.md` §4 reading units and §6 furniture;
  `backend/app/composition/layout.py` (`_reading_unit`, `_rows_per_block`,
  `_place_story`, `_start_section`) and `page_contract.py` (`BRIEF_ROWS_MAX`);
  `frontend/src/lib/reader/PlacedSheet.svelte`, `frontend/src/lib/layout/page.ts`
  (`sectionLabels`), `frontend/src/lib/server/fixtures/page-contract-edition-no1.json`.
- **Method and tools:** TDD: failing composer tests first (brief charges a
  source row; a brief block's first placement charges two label rows and stamps
  `display.label`; label suppressed where band/shared label already names the
  sheet), then composer, then frontend render tests and fixture update.
  Verify in the browser with `SAMPLE_EDITIONS=1 npm run dev` + Playwright
  screenshot, and against the no-clipping e2e (`page-geometry.e2e.ts`).
  Draft ADR-0024 for the gated composition seam; update `docs/page-contract.md`.
- **Independent proof:** `make verify-full` (pytest incl. the corpus replay and
  contract checker, svelte-check, vitest, Playwright, OpenAPI drift); a
  screenshot of A1 showing the "In Brief" header and source lines with no
  clipped or overflowing cell.
- **Rewritten ask:** Change the composer, the contract, and the renderer so
  that (1) a brief prints its source on a charged row under its body and the
  first brief of a brief block prints a charged two-row "In Brief" label
  above it, and (2) the brief role prints at the 13 px ladder step with a
  4-line body clip, entries charged at exactly what prints and drawn with a
  tight leading, so the rail reads as a rail — the contract docs, checker,
  fixtures, and frontend move with it, old editions render unchanged, and the
  page contract holds end to end.

## Budget
- max_attempts: 3
- max_duration: 4h
- max_tool_calls: 60

## Exception policy
- on_verification_failure: retry_once_then_block
- on_seam_warning: recall_rules_then_continue
- on_budget_exhausted: block_with_incomplete_list

## Plan
1. ADR-0024 (In Brief rail: block furniture, 13 px brief step, content-sized
   entries) + `docs/page-contract.md` numbers (§5 brief row 2+4+1+1 = 8, §6
   ladder wording, role sizes).
2. Composer: `BlockItem.source`; `display.brief.source`; source row in
   `_rows_per_block`; label rows + `display.label` in `_place_story`;
   `BRIEF_ROWS_MAX` 9 → 10. Failing tests first.
3. Backend: update contract tests + corpus fixture; `check_page_contract` stays green.
4. Frontend: types (`BriefDisplay.source`, `display.label`), `blockLabels()` in
   page.ts, PlacedSheet draws label + source; update the contract fixture JSON.
5. Frontend tests (render + page-geometry e2e) green; screenshot A1 and compare
   against the mockup.
6. `harness check`, captures, verify gates.
7. Compact rail (this task's expansion, `docs/in-brief-rail-design.md`):
   failing composer tests first (brief at 13 px metrics; 4-line clip; a short
   brief charges fewer rows than a clipped one; pull-quote still at the body
   step), then `ROLE_TYPE_PX` brief/rail 13, `BRIEF_BODY_LINES` 4, `BODY_PX`
   decoupling in the quote measurement, then the renderer (ROLES +
   CONTRACT.typePx 13, brief body 13px/1.42 leading, faint bottom rule),
   contract docs, fixture check, `make verify-full`, screenshot A1.

## Progress
- Approved follow-up verified: failing solver and compact-row tests reproduced
  the original defect, then passed after the 8+4 constraint, group-label fix
  and atomic pixel charge. A third authored rail exposed a candidate-set
  fallback; added the narrow-tail candidate with its own regression test.
  A real-solver synthetic browser fixture is checked for exact regeneration.
  Playwright verifies heading, right-hand placement, 13px italics, pointers,
  adjacent cells and less than one row of unused space per fixture entry.
  `make verify-full` passed: 833 backend/harness tests (6 known skips),
  374 frontend tests, 80 Playwright tests (both runs in the target),
  svelte-check 0 errors/warnings, ruff/Pyrefly/import-linter clean.
  First full run caught a class-order-dependent legacy render assertion;
  appending the new source class preserved that test's existing selector.
  Inspected `harness-local/tmp/compact-inbrief-after.png`; this is synthetic
  content drawn by the real renderer, not a rewritten user edition. The
  temporary preview process was stopped. Docker/OpenAPI remain CI checks.
- Follow-up approved by the user: use the existing newspaper-front-page.html
  mockup, not a new study. Keep a stable 8+4 lead/right-hand rail arrangement,
  keep the In Brief heading above the group, and charge the compact italic
  entry's actual pixel height rather than one 26px row per small-type line.
  Add regression tests against the real solver (not only authored spans),
  atomic entry placement, and browser-measured entry slack. New compact
  measurement is marked in display.brief so old editions retain their draw.
  Scope remains TASK-DK0048 on the existing feat/reader-shell branch; preserve
  the other active tasks' uncommitted changes. No edition UPDATEs.
- 2026-10-21: Structure landed (previous session): the two-row "In Brief"
  block header, the micro source line on its charged row, the faint
  separators. The user then asked for the rail to read as a rail — decision
  (a) 13 px step, (b) pack by content — recorded in
  `docs/in-brief-rail-design.md`.
- 2026-10-23: The 13 px change built TDD-first. Composer: `ROLE_TYPE_PX`
  brief/rail 13, `BRIEF_BODY_LINES` 4, `BRIEF_ROWS_MAX` recomputes to 8,
  `BRIEF_TYPE_SPEC` in the shipped italic metrics face
  (`source-serif-4-400-italic.json`), pull-quote pinned to the new `BODY_PX`
  constant. Frontend: `CONTRACT.typePx` brief/rail 13 and `bodyLines` 4,
  `ROLES` titlePx 13, the brief body drawn at 13 px / 1.42 / italic via the
  `.story-body.brief-body` class (the double selector outranks the
  reader-size utilities, so the reader setting stops touching the rail).
  ADR-0024 drafted; `docs/page-contract.md` table and the layout.py docstring
  moved with the code. Captures: the pull-quote coupling trap, the
  per-line-rows lesson, the italic-metrics success.

## Recall
### 2026-10-21T18:08:08+00:00 composition: RULE-006, INBOX, INBOX, INBOX, INBOX
### 2026-10-21T18:08:08+00:00 rendering: INBOX, INBOX, INBOX, INBOX, INBOX
<!-- `harness recall --domain D --for TASK-DK0001` appends one `### ` line per domain.
     The gate (check --fail-on-seam) requires a line per touched seam domain. -->

## Artifacts
- ADR: docs/adr/0024-the-in-brief-rail-prints-at-the-thirteen-pixel-step.md
- Design: docs/in-brief-rail-design.md (builder-checked; status section)
- Metrics: backend/app/composition/metrics/source-serif-4-400-italic.json
  (generated by scripts/gen_font_metrics.py from the same WOFF layout.css
  loads)
- Code: backend/app/composition/{page_contract.py,layout.py},
  frontend/src/lib/{layout/page.ts,reader/PlacedSheet.svelte},
  docs/page-contract.md, backend/tests/test_composition_layout.py

## Claims
- kind: command_ran
  command: make verify-fast
  result: pass (627 backend/harness tests, 6 known skips; svelte-check 0 errors/warnings)
- kind: command_ran
  command: make verify-full
  result: pass (833 backend/harness tests, 6 known skips; 374 Vitest; 80 Playwright twice)
- kind: file_exists
  path: docs/adr/0024-the-in-brief-rail-prints-at-the-thirteen-pixel-step.md
- kind: criterion_met
  criterion: the brief role prints at the 13 px ladder step, italic, with a
    4-line body clip, charged at exactly what it prints; entries pack by
    content; the pull-quote stays at the body step
  evidence: test_composition_layout.py (brief charges at 13 px metrics; the
    short-brief packs-rows test; test_the_pull_quote_stays_at_the_body_step);
    make verify-fast green

## Blockers
- None for implementation. ADR-0024 remains proposed for human review before
  merge. Existing editions intentionally retain their frozen placements;
  the correction is visible on a newly composed edition, not a refresh.

## Terminal Status
- **Current state:** Verified implementation, ready for review. Live-usage
  defects are now covered by real-solver regressions and browser measurement;
  full suite passed. No user edition or unrelated active task was changed.
- **Next action:** User reviews the screenshot and a newly generated edition.
  On a PR request, complete the harness PR/task-close flow.
- **PR:** https://github.com/dkhatod/thedailytea/pull/89
- **Merge commit:**

## Verification

``` bash
make verify-full
```

Proof: `harness-local/tmp/inbrief-verify-full.log` (local),
`backend/tests/test_in_brief_rail.py`,
`frontend/src/lib/reader/brief-rail.render.test.ts`,
`frontend/tests/compact-brief.e2e.ts`.

New fixture: `frontend/src/lib/server/fixtures/compact-brief-edition.json`.
Regenerate with `PYTHONPATH=backend uv run python -m tests.brief_rail_fixture`.
Preview: `harness-local/tmp/compact-inbrief-after.png` (local).
- **PR:** https://github.com/dkhatod/thedailytea/pull/101
