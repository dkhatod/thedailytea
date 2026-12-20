# receipt-scope-fix-1 — work log

**Wall clock:** 2026-12-20T18:12:22-05:00 → 2026-12-20T18:30:00-05:00   **Commands:** 40   **Guarded seconds:** ~120 s
**Tip at start:** 2b8bd7be0   **Tip at end:** local lane commit (not pushed)   **Files touched:** code/tests/worklog

## LOG

```jsonl
{"t": "2026-12-20T18:12:22-05:00", "stamp": "observed", "why": "lane start"}
{"t": null, "stamp": "none", "cmd": "git coworktree add -b lane/receipt-scope-fix-1 /private/tmp/wt-receiptscope 2b8bd7be017d17e5448b6f3de091f15620a95011", "exit": 0, "why": "worktree at pushed tip"}
{"t": null, "stamp": "none", "cmd": "gh api repos/dkhatod/thedailytea/actions/artifacts/17392308204/zip; grep missingFrames", "exit": 0, "why": "CI artifact test-visibility-50690452795-1 carried the missing traceback: expected (pictures=1, printed=0, broken=1, missingFrames=1), got index 3 diff 0 != 1"}
{"t": null, "stamp": "none", "cmd": "uv run pytest scripts/edition_reel/tests/test_picture_fetch.py::test_undecodable_cached_image_is_counted_broken_and_fails_the_shot -q", "exit": 0, "why": "baseline passed locally; failure is hydration timing on Linux CI"}
{"t": null, "stamp": "none", "cmd": "temporary page.mjs 3s script delay; pytest -k undecodable_cached_image", "exit": 1, "why": "reproduced exact CI red locally: (1,0,1,0) vs (1,0,1,1), missingFrames 0 != 1; restored page.mjs"}
{"t": null, "stamp": "none", "cmd": "uv run pytest scripts/tests/test_land_suite_scope.py::test_suite_paths_cover_every_pytest_root -q", "exit": 1, "why": "red first: SUITE_PATHS omitted harness/devx/tests and scripts/edition_reel/tests"}
{"t": null, "stamp": "none", "cmd": "uv run pytest scripts/tests/test_land_suite_scope.py -q", "exit": 0, "why": "14 passed after widening SUITE_PATHS and adding pytest-root guard"}
{"t": null, "stamp": "none", "cmd": "temporary page.mjs 500ms script delay after fixes; pytest -k undecodable_cached_image", "exit": 0, "why": "green under forced pre-hydration image failure: 1 passed in 13.40 s; restored page.mjs"}
{"t": null, "stamp": "none", "cmd": "uv run pytest scripts/edition_reel/tests/test_picture_fetch.py scripts/edition_reel/tests/test_page_png.py scripts/edition_reel/tests/test_picture_fetch_hardening.py -q", "exit": 0, "why": "48 passed in 14.59 s"}
{"t": null, "stamp": "none", "cmd": "uv run pytest scripts/tests/test_land_suite_scope.py scripts/tests/test_land_check.py scripts/tests/test_land_check_red.py scripts/tests/test_land_check_review.py scripts/tests/test_land_check_workers.py scripts/tests/test_land_suite_selection.py scripts/tests/test_verify_tally.py scripts/tests/test_suite_green_stdout.py scripts/tests/test_landing_obligations.py scripts/tests/test_landing_receipt_evidence.py -q", "exit": 0, "why": "103 passed in 27.75 s after updating temp-repo fixtures to create every SUITE_PATHS root"}
{"t": null, "stamp": "none", "cmd": "cd frontend && npx vitest --run src/lib/curated/Primitive.render.test.ts --reporter=dot", "exit": 0, "why": "21 passed"}
{"t": null, "stamp": "none", "cmd": "make verify-static-changed BASE=2b8bd7be017d17e5448b6f3de091f15620a95011", "exit": 0, "why": "green: ruff/format/pyrefly, doc checks, context-map, sizes 0 over budget, comments 0 unmarked added"}
{"t": null, "stamp": "none", "cmd": "make lane-finish LANE=receipt-scope-fix-1 BASE=2b8bd7be017d17e5448b6f3de091f15620a95011", "exit": 0, "why": "final lane-finish check"}
```

## 1. Where I started, and why there

Pushed tip 2b8bd7be0 failed verify backend at owner-tests exit 2 on one node, while the land-suite receipt's SUITE_PATHS covered only scripts/tests, backend/tests and harness/tests. I read the brief, AGENTS.md, land_suite_config.py, land_check.py, verify_changed.py, workflows, the failing test and worklogs, then fixed the two independent defects.

## 2. The recon that paid, and the recon that did not

- Paid: downloading test-visibility artifact 17392308204 — the CI summary had no traceback, the artifact pytest output named the exact condition (missingFrames 0 != 1).
- Paid: reproducing the exact CI tuple by temporarily delaying page.mjs script requests so the corrupt image errored before Svelte hydration; this proved the race instead of guessing.
- Paid: discovering every pytest root by walking test_*.py/*_test.py under a tests/ directory (5 roots: backend/tests, harness/tests, harness/devx/tests, scripts/tests, scripts/edition_reel/tests). Top-level scripts/test_*.py are tools, not pytest tests.
- Did not pay: assuming local green meant Linux green; the test was timing-dependent.

## 3. Decisions, and what decided them

- Root causes: (1) workflow-handling + product-test bug — page.mjs counted SSR DOM before Svelte hydration, and Picture.svelte's error state was attached only after hydration (onerror missed pre-hydration errors; the old $effect also reset broken on mount). Fix: dev route exposes data-hydrated after onMount; page.mjs waits for it; picture-watch.ts action on the always-present picture wrapper checks complete/naturalWidth===0 on mount, captures img error events, resets on src change. (2) visibility-harness — SUITE_PATHS was a hand-maintained three-root tuple; widened to all five roots in existing order and added a fail-closed regression test asserting SUITE_PATHS equals discovered pytest roots. No budget raised: Picture.svelte went 205→201 lines.
- Updated docs/testing-and-deployment.md and land_check.py docstring to name every pytest root as the receipt scope.

## 4. Dead ends, with their price

- The first Picture.svelte fix grew the file to 218 lines over its 205 budget; replaced inline state/effect with the picture-watch action on the wrapper, staying under budget without raising it.
- The initial temp delay of 3s per script left hydration slower than page.mjs's count; after adding the hydration wait, a 500ms delay reproduces the race and proves green (14.12 s).
- Widening SUITE_PATHS broke three real-observer tests whose temp repos created only three roots; fixed their fixtures to create every SUITE_PATHS root (no assertions weakened).

## 5. What I could not find

No Linux machine locally; the Linux-only failure was reproduced via deterministic pre-hydration timing (same assertion and tuple) and the CI artifact, not by running Ubuntu.

## 6. Where I waited

No >=30 s waits; the full focused pytest runs were 14.6 s and 27.8 s; the temporary delayed-hydration run was 14.1 s.

## 7. What I would delete, and what I would keep

Delete the hand-maintained pytest-root list and the shooter's assumption that SSR DOM is hydrated. Keep the root-discovery guard and the explicit hydration marker.

## 8. What I would tell the next lane, in three lines

1. A browser shot must wait for hydration before reading hydrated attributes; SSR HTML looks ready too early.
2. An img that failed before hydration never fires a post-hydration onerror: check complete/naturalWidth 0 on mount and capture errors on a stable ancestor.
3. Any list of pytest roots needs a discovery test; append new roots without reordering the existing SUITE_PATHS semantics.

## 9. Honest numbers

- Red→green scope: 1 failed (omitted harness/devx/tests, scripts/edition_reel/tests) → 14 passed.
- Red→green CI condition: exact (1,0,1,0) mismatch reproduced with old code under temporary delayed scripts → (1,0,1,1) green under 500ms delayed scripts (13.40 s) and normal run (2.96 s).
- Owning tests: 48 passed edition_reel focused, 103 passed land/config focused, 21 passed frontend render test.
- Static: make verify-static-changed green; 0 over budget, 0 unmarked comments added.

## 10. Tools I did not use, and why

- `make find`: `not_used` — located files by brief paths and grep.
- `make explain`: `not_used` — read source and gates directly.
- `make cost`: `not_run` — no heavy suite started.
- `make verdict`: `not_run` — no merge/push.
- `make lanes`: `not_used` — single worktree.

## Ambition and reframe

**Goal beyond the goal:** make the evidence shooter measure the hydrated reader, not an SSR shell, and make the landing receipt's scope fail closed against any future pytest root. **Reframe:** the CI red was not a flaky test to retry but two missing boundaries — hydration readiness and failed-image state ownership; the scope blind spot was not a missing tuple entry but an unguarded hand list. **Friction:** CI owner-tests summary omitted the traceback, costing an artifact download to find missingFrames 0 != 1 → print the assertion detail in the land-check summary.
