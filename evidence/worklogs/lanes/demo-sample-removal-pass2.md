# demo-sample-removal-pass2 — work log

**Base:** `lane/demo-sample-removal` @ `a77b49a3e` (branch `lane/demo-sample-removal-pass2`, worktree `/tmp/wt-dsr2`);
rebased onto the floor tip `origin/land/final5` (see below).

## LOG

```jsonl
{"t": "2026-12-16T16:31:39-05:00", "stamp": "derived", "why": "lane start"}
{"t": null, "stamp": "none", "cmd": "uv run pytest backend/tests/test_curated_measure_cells.py backend/tests/test_curated_page_air.py backend/tests/test_curated_page_air_measured.py -q", "exit": 0, "why": "after restoring plan_demo.json + plan_artpaper.json: 13 passed (was 8 failed, 5 passed)"}
{"t": null, "stamp": "none", "cmd": "PREVIEW_PORT=4393 FAKE_API_PORT=4390 npx playwright test (11 fixture-slug specs)", "exit": 1, "why": "107 passed, 4 failed, 1 skipped (same 4 at base 8c4d8e04f)"}
{"t": null, "stamp": "none", "cmd": "PREVIEW_PORT=4493 FAKE_API_PORT=4490 npx playwright test (11 fixture-slug specs) at 8c4d8e04f", "exit": 1, "why": "106 passed, 5 failed, 1 skipped: the same 4 reds + magazine-motion:99 load flake (12 passed alone)"}
{"t": null, "stamp": "none", "cmd": "npx vitest --run src/lib/layout/adapt.test.ts src/lib/layout/fixture-roundtrip.test.ts ...", "exit": 0, "why": "touched unit tests"}
{"t": null, "stamp": "none", "cmd": "npx vitest --run", "exit": 0, "why": "172 files / 1714 tests"}
{"t": null, "stamp": "none", "cmd": "npm run check", "exit": 0, "why": "svelte-check 0 errors, 3 pre-existing warnings"}
{"t": null, "stamp": "none", "cmd": "PREVIEW_PORT=4393 FAKE_API_PORT=4390 npx playwright test src/routes/papers/edition.e2e.ts", "exit": 0, "why": "19 passed after the count comment"}
{"t": null, "stamp": "none", "cmd": "uv run python scripts/verify_changed.py --base 8c4d8e04f --plan", "exit": 0, "why": "routes to whole suite; no test attributed to deleted fixtures"}
```

## 1. Blocker 1 — restored fixtures (FIXED)

`backend/tests/page_air.py:61` builds the fixture path with an f-string (`plan_{name}.json`), so the lane's
literal grep for `plan_demo` reported "0 tracked refs". Restored both files unchanged from `8c4d8e04f`
(`5621768ac`): the three backend test modules go from the review's 8 failed / 5 passed to **13 passed**
(`uv run pytest backend/tests/test_curated_measure_cells.py backend/tests/test_curated_page_air.py
backend/tests/test_curated_page_air_measured.py -q`, 130.9 s).

Grep for the other deletions across the whole tree (tracked + untracked, excluding node_modules/.venv/.git):
`SAMPLE_EDITIONS`, `beat-demo`, `beat_demo`, `_beat_demo`, `plan_demo`, `plan_artpaper`, `fixture-(demo|quiet|limited)`,
`papers/(demo|quiet|limited)/` hit only `STATE.md`, `evidence/e2e-triage.md` and this lane's worklogs. No test or
module reads them.

## 2. Blocker 2 — the true Playwright census (FIXED)

Both runs used the review's exact 11-spec command. Tip (ports 4393/4390): **107 passed, 4 failed, 1 skipped**.
Base `8c4d8e04f` (ports 4493/4490): **106 passed, 5 failed, 1 skipped** — the same four, plus
`tests/magazine-motion.e2e.ts:99:1` (`a bar-height change re-centres the cover without a window resize`),
which is a load-sensitive flake: rerun alone at base it is **12 passed**. The four failing tests are identical at both trees:

- `tests/compact-brief.e2e.ts:8:1` — a composed front page has a labeled, compact italic rail beside the lead
  (`entry.slack` > -ROW)
- `tests/page-geometry.e2e.ts:40:1` — no block leaves its cell, on any page (`A1 front:2..5: content is 2px taller than its cell`)
- `tests/reader.e2e.ts:108:1` — the momentum that closes the reader does not turn a page behind it
- `tests/reader.e2e.ts:1045:1` — `[Memory2]` the article offers a quiet "Not this one" that says what it did
  (`:1046` at base; this lane shortened the file by one line)

Not caused by the lane, but the lane's "59 passed and 2 base-red" was wrong; corrected in
`evidence/worklogs/lanes/demo-sample-removal.md` too.

## 3. Followups

- **Taken:** `adapt.test.ts` direct unit test for `displayFrom` (`label`, `brief.compact`, `presented_as`, and the
  no-fields case) — 2 new cases, `npx vitest --run src/lib/layout/adapt.test.ts` 103 passed.
- **Taken:** `frontend/src/lib/layout/fixture-roundtrip.test.ts` — every `FIXTURES` slug round-trips
  `fixtureDetail -> toEdition` on the fields the DTO carries (7 tests). `tests/fake-api.mjs` now exports
  `FIXTURE_DETAILS`/`fixtureDetail` and starts the server only when run as main; `// @ts-nocheck` keeps the
  previously-unchecked `.mjs` out of svelte-check. The round-trip surfaced mirror gaps that the DTO has no slot
  for (`platform`, `pullQuote`, `durationMinutes`, image without `url`/caption, `display.facets`) and untyped
  fixture extras (`geometry.marginMm`, `contract.figure`, layout section config fields) — listed in FOLLOWUPS
  for the owner; no current spec asserts them.
- **Tried and reversed with evidence:** the review suggested running `every story has a control that opens it`
  on `/papers/placed/editions/45` with `>10`. Measured at tip: `article.story` count there is **0** (the 14-story
  fixtures render `PlacedSheet`/`.placed-sheet`, not EditionPage's `StoryShell`); `>0` is restored with a comment
  explaining why the stronger bound needs a >10-story EditionPage fixture. Re-run `edition.e2e.ts`: 19 passed.
- **Noted in FOLLOWUPS (harness owner):** `verify_changed.py --plan` attributes no test to the deleted
  `plan_*.json` (f-string reads); names only `_beat_demo.py` and the three Playwright configs.
- **Updated:** `evidence/e2e-triage.md` provenance note (rows 12–14 moved/removed with the sample edition) and
  `frontend/src/lib/layout/types.ts` `paperName` example.
- **Left for the manager:** `adapt.ts` maps no `notices` (pre-existing at base; review followup), and the
  stand-in mirror gaps above.

## 4. Rebase and re-derive

- Rebased `lane/demo-sample-removal-pass2` onto the floor tip `origin/land/final5` = `9b6d5adb5`
  (25 commits ahead of the lane's `8c4d8e04f`). `STATE.md` conflicted once (took the lane's then rewrote it);
  the two census-only commits and the old walls commit were skipped because they are derived (`census.json`,
  `tip_stamps.json`) and both bases had moved them — re-deriving at the new tip replaced them.
- `scripts/rederive.py` at `a2880f116`: census updated (`check_sizes` 439→438, `tip-audit` consumer 59→60,
  `orphan_lines` 38936→38935), EXPECTED 169 and reachable counts unchanged, report page unchanged (--check green),
  4 of 4 walls stale because our `Makefile` and `scripts/check_sizes.py` moved their inputs; walls refreshed with
  their own commands: sabotage 43/43 (120.3 s), parameter-proofs 17/17 (61.6 s), scenarios 49 (5.3 s), parity 76
  (10.7 s). First rederive attempt ran all four but **refused to record** because a worklog edit made the tree
  dirty mid-run: 200 s of wall commands spent for no stamp; commit before refreshing.
- `make quick` / final checks: recorded below and in the report. `verify-changed --plan` at base `9b6d5adb5`
  still routes to the whole suite (deleted `_beat_demo.py` + Playwright configs), so it was not started per HEAD.

## 5. Checks at the final commit

- `uv run pytest backend/tests/test_curated_measure_cells.py backend/tests/test_curated_page_air.py
  backend/tests/test_curated_page_air_measured.py -q`: **13 passed** (125.99 s) at the rebased tree.
- `npx vitest --run`: **172 files / 1714 passed** (5.6 s; the lane tip was 171 / 1705, +1 file, +9 tests:
  7 round-trip + 2 `displayFrom`). Touched files only: 7 files / 130 passed (1.2 s).
- `npm run check`: **0 errors, 3 warnings in 2 files** (the two pre-existing Svelte warnings).
- `edition.e2e.ts`: **19 passed** (12.0 s); `edition.e2e.ts + edition.api.e2e.ts` 29 passed pre-revert.
- 11-spec Playwright census: tip **107 passed / 4 failed / 1 skipped**; base **106 / 5 / 1** (4 same + 1
  load flake, 12 passed alone).
- `make check-sizes-changed BASE=9b6d5adb5`: **1 changed file, 0 over budget** (`scripts/check_sizes.py`
  438/439); `make verify-static-delta BASE=9b6d5adb5`: **PASS, 0 introduced / 0 pre-existing**.
- `verify_changed.py --base 9b6d5adb5 --plan`: still routes to the whole suite (deleted `_beat_demo.py` +
  three Playwright configs; no test attributed to the deleted fixtures) — **not started** per HEAD.
- `make tip-audit ARGS=--require-tip`: after walls-refresh at `f0f4a9710` it was **65/66, 1 red** (only the
  suite receipt stale at `5624084ece9d`); `make land-suite` on this clean tree writes the receipt and the
  final audit is **66/66, 0 red, 0 of 4 walls stale** (the receipt commit is the last; changes nothing else).

## 6. Three lines for the next lane

- `plan_of()` builds `plan_{name}.json`; grep for fixture names must include f-string prefixes, and deleting
  `backend/tests/fixtures/*` needs a reader check, not a literal grep.
- The 11 fixture-slug specs have **4** base reds, not 2: compact-brief slack, page-geometry A1 cell, and two
  reader.e2e tests (`:108` momentum, `:1045` Memory2).
- `fixture-roundtrip.test.ts` pins the fake-api ↔ adapt mirror for DTO-carried fields; extending the DTO means
  extending `fixtureItem` and that test.


## 10. Tools I did not use, and why

**Recorded after the fact from this log's own commands.** A verb the log never mentions is
marked unknown: the log cannot tell whether that verb was unneeded or simply unrecorded.

- `make find` — `not_known`: this row was derived from the log's own commands after the lane closed
- `make explain` — `not_known`: this row was derived from the log's own commands after the lane closed
- `make cost` — `not_known`: this row was derived from the log's own commands after the lane closed
- `make verdict` — `not_known`: this row was derived from the log's own commands after the lane closed
- `make lanes` — `not_known`: this row was derived from the log's own commands after the lane closed
