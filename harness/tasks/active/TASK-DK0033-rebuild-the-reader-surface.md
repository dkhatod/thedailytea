---
id: TASK-DK0033
title: "Rebuild the reader surface"
owner: "Dhruv Khatod"
branch: "feat/reader-shell"
base: "178fa06b32fbd97a4b73dc362a5fe6ef3d686e48"        # HEAD sha at task creation; the gate diffs base..HEAD
status: READY_FOR_REVIEW
subproject: "reader"
depends_on: ["TASK-DK0032"]
created: "2026-10-20"
updated: "2026-10-20"
---

## Goal

Replace the product reader with the approved rebuild: a warm, Apple-grade bar
with page tabs, three modes (Newspaper, Magazine, Single page), the zoom ladder
and gallery, the Magazine cover and leaf turn, the Single-page stack, and a
distraction-free article overlay with background, type, highlights and notes.
Keep the server-rendered no-JS edition, semantic reading order, print, reduced
motion and the existing reader-preferences API. Verified with `svelte-check`,
Vitest, and Playwright assertions plus screenshots on desktop and phone.

## Non-goals

- No backend, migration, API or generated-client change (ADR-0015 stays proposed).
- No new composer, re-pagination, or historical edition changes.
- No social, export, spaced-repetition or bulk annotation workflow.
- No home/onboarding/paper-editor redesign.
- No new persisted preference fields; article theme/font and default zoom are
  a browser-local cache until ADR-0015 lands.

## Definition
- **Beyond the ask:** preserve every accessibility commitment the visual pass
  could quietly break — keyboard-only page turning and marking, focus return to
  the exact paper camera after an article, visible focus, reduced-motion parity,
  a readable no-JS page, and touch-sized targets. Also guard the known gesture
  defects: one gesture is one move, an armed edge always clears, and a mode
  switch keeps the current page fixed on screen.
- **Raw material:** `docs/mockups/reader-rebuild-review.html` and its browser
  test; `docs/reader-rebuild-design.md` (all sections); `docs/adr/0014-reader-state.md`
  and `docs/adr/0015-reader-rebuild.md`; current `frontend/src/lib/reader/*`,
  `frontend/src/lib/layout/*`, `frontend/src/lib/renderers/*`;
  `frontend/src/lib/server/fixtures.ts` (DEMO); `frontend/src/routes/layout.css`;
  the reader render/Vitest suite; `docs/README.md` test contract.
- **Method and tools:** Svelte 5 runes with pure, unit-tested modules for camera,
  grouping, gesture runs, desk layout and settings; CSS custom-property tokens
  and a generated SVG grain tile; transform-only animation; Playwright + Chromium
  DevTools for real interaction and screenshots; `npx svelte-check`; Vitest
  server-render tests; `make verify-fast` before READY_FOR_REVIEW.
- **Independent proof:** the browser, not the code, shows the bar, three modes,
  cover, turn, gallery, article overlay and notes working at 1440x900 and
  390x844 with reduced motion; server-render tests prove every story still
  appears without JavaScript; the existing prefs round-trip still passes.
- **Rewritten ask:** "Rebuild the reader in the product with the approved mockup's
  appearance and interaction model, keep the existing backend preference
  contract and all fallbacks, and prove it in a browser."

## Budget
- max_attempts: 3
- max_duration: 4h
- max_tool_calls: 50

## Exception policy
- on_verification_failure: retry_once_then_block
- on_seam_warning: recall_rules_then_continue
- on_budget_exhausted: block_with_incomplete_list

## Plan
1. Add paper/ink/desk tokens, grain, press mark, focus and print rules that
   every reader surface shares.
2. Rebuild the reader state model: prefs ↔ three modes, camera, zoom ladder,
   gallery, cover, gesture runs and edge arming, single-page stack.
3. Replace the chrome with an Apple-grade bar, page strip, mode segmented
   control, scale cluster, settings sheet and contents; add the cover.
4. Rebuild the article overlay: theme/font/size popover, selection toolbar,
   notes panel/sheet, highlights, focus and Escape order.
5. Update tests (pure modules, render, Playwright), remove dead components,
   verify fast and full, capture lessons, screenshot both viewports.

## Progress
- 2026-10-20: Created task. Owner chose frontend-only prefs, warm editorial +
  Apple materials, full interaction fidelity, and hard replacement with no-JS
  fallback.
- 2026-10-20: Rebuilt the shared paper system: newsprint/bright tokens, generated
  grain, pressed ink, print overrides, focus rules and the Source Serif reading
  face. Replaced the toolbar with a compact translucent bar (paper name, page
  strip, mode segmented control, gallery-first zoom ladder, full-size gear).
- 2026-10-20: Rebuilt the camera and input model: three modes from the existing
  prefs record, fitted opening scale, gallery as the outer rung, magazine cover
  leaf with a single-plane 3D turn, edge arming with a visible hint, one-run
  wheel guard, single-page stack with snapping, keyboard movement, reduced
  motion and a visible end-of-edition state.
- 2026-10-20: Rebuilt the article overlay: independent light/sepia/night palette,
  serif/sans choice, text-size ladder, selection toolbar, keyboard H/N marking,
  notes panel on wide screens and bottom sheet on phones, focus trap, Escape
  order and focus return to the exact paper camera.
- 2026-10-20: Fixed the issues the browser found: hydration crash on unplaced
  editions, the 415 SvelteKit action path, the `.story` hover collision in the
  article, cover framing, the stale 108% opening scale, and the sample fixture's
  running-head overlap.
- 2026-10-20: Owner review round. Fixed four reported defects: (1) pointer zoom
  drifted because `clampCamera` re-centred a page that fits on every wheel step
  — zoom is now anchored and unclamped, and `clampCamera` no longer re-centres
  (verified: cursor-anchored zoom drift is 0.0 px over four steps at three
  anchor points); (2) single page now fits the page in **both** directions and
  stops at 100%, so a whole page is visible without scrolling; (3) the magazine
  turn was rebuilt: virtual book pagination (spread 0 is now [inside cover | page
  1], pages 2+ pair as usual) so the cover folds onto the title opening, the
  camera is driven *by* the turn instead of by a racing CSS transition, the
  perspective was raised to 9000px so the leaf no longer balloons past the book,
  the whole-book shade overlay was replaced with per-face and cast shading, the
  `filter: drop-shadow` that flattened `preserve-3d` was removed, and the turn is
  560ms ease-in-out-quad; (4) the cover contents grid now fills the card
  (equal-height rows, larger thumbnails).
- 2026-10-20: Newspaper reading is a two-page spread in a 2-column desk again (a
  3-column desk made a B1/C1 spread straddle two rows, so the camera had to zoom
  out to hold both); the gallery re-flows the same sheets into a 3-column
  contact sheet, and its fit pad was widened so pages render ~257px instead of
  ~165px. The edition number beside the wordmark was removed from the bar.
- 2026-10-20: Owner review round two. Approved ideas built: per-edition reading
  position in `localStorage` (`tdt-reader-pos-v1`), double-click / double-tap to
  toggle fit and 150% at the touched point, a one-page-at-a-time magazine on
  phones (`narrow` = stage under 700px: the book is one page wide, the leaf
  turns about its left edge), a focus band that hides off-spread sheets in
  newspaper reading, and page announcements through the bar's existing
  `aria-live` range label.
- 2026-10-20: Defects fixed in the same round: single page scrolls and pages with
  the arrow keys and its wheel pan is clamped to the whole desk so the stack
  moves; zooming out past a whole page now steps to the gallery on the wheel as
  well as the button, and zooming in from the gallery opens the page under the
  pointer; wheel zoom follows the wheel's own size with a 240% ceiling
  (`ZOOM_MAX`); the magazine loops (last leaf closes onto the cover, and
  turning back from the cover reopens the last spread); the closing turn keeps
  the cover on both leaf faces so no blank inside-cover "ghost" page crosses the
  screen; the running head moved out of a composed grid row into the page's top
  margin, so story text no longer prints through it.
- 2026-10-20: Verification: `make verify-fast` pass; `cd frontend && npm run test`


  pass (Vitest + 48 Playwright, including the 10 new reader tests). `make
  verify-full` reaches the backend and fails on a pre-existing cuts endpoint bug
  (see Blockers); the earlier 60 backend errors were disposable-test-database
  pollution.
- 2026-10-20: Owner feedback follow-up: fitted Magazine pointer/trackpad swipes
  preview only the leaf, then commit or retract; Newspaper arrow keys slide
  spreads on their requested axis; gallery outlines the previous spread and
  pointer zoom fits the selected two-page spread (a lone last page stays lone).
  Same-gesture wheel events cannot overshoot that first fit. New browser tests
  cover all four arrows, fit from a page corner, both swipe inputs and short
  release. Fast gate passes; full gate has two unrelated backend failures.

## Recall
### 2026-10-20T00:13:15+00:00 frontend: INBOX, INBOX, INBOX
### 2026-10-20T00:13:15+00:00 layout: INBOX, INBOX
### 2026-10-20T00:13:15+00:00 rendering: none
### 2026-10-20T00:13:15+00:00 testing: INBOX, INBOX, INBOX

## Artifacts
- `frontend/src/lib/reader/Reader.svelte` — camera, modes, cover, turn, input,
  position memory, zoom ladder and the one-page phone book.
- `frontend/src/lib/reader/ReaderBar.svelte` — compact Apple-grade chrome.
- `frontend/src/lib/reader/ReaderSettings.svelte` — paper, opening scale, motion.
- `frontend/src/lib/reader/CoverPage.svelte` — magazine cover and miniatures.
- `frontend/src/lib/reader/ArticleReader.svelte` — full-article reading surface.
- `frontend/src/lib/reader/{camera,gestures,settings,desk,groups,marks}.ts` — pure model.
- `frontend/src/routes/layout.css` — paper/ink/grain/print tokens.
- `frontend/src/routes/api/reader-prefs/+server.ts` — honest JSON save route.
- `frontend/tests/reader.e2e.ts` — 25 browser tests, including five follow-up behavior checks.
- `frontend/src/lib/reader/*.test.ts` — 97 reader unit tests.
- `docs/mockups/reader-rebuild-review.html` — the reference, unchanged.
- `frontend/src/lib/reader/{SheetGallery,PlacedSheet}.svelte` — current-spread
  outlines in the gallery and the sheets used by directional arrow transitions.
- `docs/reader-rebuild-design.md` — revised gallery and fitted Magazine motion.

## Claims
- kind: command_ran
  command: make verify-fast
  result: pass (ruff, pyrefly, import-linter, 457 backend tests, svelte-check 0 errors/0 warnings)
- kind: command_ran
  command: cd frontend && npm run test
  result: pass (all Vitest; 48 Playwright tests, including 10 reader tests)
- kind: command_ran
  command: make verify-full
  result: fail in backend/tests/test_edition_api.py::test_get_edition_cuts_returns_itemised_cuts (pre-existing; see Blockers)
- kind: criterion_met
  criterion: Three modes, gallery, magazine cover and leaf, article overlay, notes, reduced motion, no-JS fallback
  evidence: `frontend/tests/reader.e2e.ts`; screenshots at 1440x900 and 390x844
- kind: criterion_met
  criterion: Existing reader-preference contract still round-trips
  evidence: `frontend/src/lib/reader/settings.test.ts` (23 tests) and the FastAPI prefs tests in verify-fast
- kind: file_exists
  path: frontend/tests/reader.e2e.ts

- kind: command_ran
  command: cd frontend && npx playwright test
  result: pass (48 tests, after updating the magazine test for the title-leaf pagination)
- kind: criterion_met
  criterion: A pointer zoom keeps the paper under the pointer
  evidence: measured world-point drift 0.0-0.3 px over four ctrl+wheel steps at three anchor points (was up to 121 px)
- kind: criterion_met
  criterion: Single page shows a whole page without scrolling
  evidence: 1440x900 stage 842px, page rendered 754px tall at 0.671 with 44px above and below
- kind: criterion_met
  criterion: The magazine cover folds onto the title opening instead of cutting
  evidence: `frontend/tests/reader.e2e.ts` magazine test (cover -> 'A1' -> 'A2-B1'); mid-turn frames captured at 1440x900

- kind: command_ran
  command: cd frontend && npx playwright test
  result: pass (54 tests, including the five new behaviour tests)
- kind: criterion_met
  criterion: The reader resumes on the page it stopped on
  evidence: reader.e2e.ts "the paper remembers the page you were reading" (B1–C1 survives a reload)
- kind: criterion_met
  criterion: Zoom has a ceiling and follows the gesture's size
  evidence: reader.e2e.ts "a double tap toggles the zoom, and the zoom has a ceiling" (240%, zoom-in disabled)
- kind: criterion_met
  criterion: The magazine closes onto its cover and loops
  evidence: reader.e2e.ts "the last leaf closes onto the cover, and the loop keeps going" (C1–D1 -> Cover -> A1)
- kind: criterion_met
  criterion: A phone magazine turns one readable page
  evidence: reader.e2e.ts "magazine is one whole page per turn on a phone" (.book-page count 1, `.is-single`)
- kind: command_ran
  command: make verify-fast
  result: pass (457 backend tests, 6 skips; svelte-check 0 errors/warnings)
- kind: command_ran
  command: cd frontend && npm run test
  result: pass (317 Vitest, 63 Playwright)
- kind: command_ran
  command: make verify-full
  result: fail (659 backend pass, 2 unrelated backend failures; see Blockers)
- kind: criterion_met
  criterion: Magazine remains fixed during fit-zoom swipes; Newspaper arrows follow their axis; gallery frames the selected spread and outlines the last spread
  evidence: frontend/tests/reader.e2e.ts (gallery remembers, arrows slide, magazine drag, trackpad and short drag)

## Blockers
- `make verify-full` is red on one pre-existing backend test:
  `backend/tests/test_edition_api.py::test_get_edition_cuts_returns_itemised_cuts`.
  `backend/app/api/v1/editions.py` selects `section_key, item_version_id,
  source_id, title_snapshot, url_snapshot, reasons` but maps `r["item_id"]`.
  This file is unchanged by TASK-DK0033 and the failure is not caused by the
  reader. The earlier 60 errors were the known shared-DB FK cleanup problem;
  after truncating the disposable test database, `test_edition_api.py` reports
  12 passed and 1 failed (this cuts test). I did not re-run the whole backend
  suite after the truncation. Latest full run: 659 backend passed, 6 skipped,
  and the same cuts failure remains.
- The latest full run also fails `backend/tests/test_main.py::test_readyz_reports_200_against_a_real_database`:
  the local database is at migration `000000000007` while the code requires
  `000000000010`. This environment issue is separate from the reader change;
  no database migration was applied during this task.
- ADR-0015 is still proposed, so article font/theme and the default opening zoom
  are browser-local; mode, text size and motion use the existing server record.

## Terminal Status
- **Current state:** READY_FOR_REVIEW — fast gate passed; 317 frontend unit and
  63 browser tests pass. Full gate still has the two unrelated backend failures
  documented above.
- **Next action:** owner reviews the reader interaction; open a PR only on the
  owner's signal, then run `task done` with the PR URL.
