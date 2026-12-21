# demo-sample-removal — work log

**Base:** `origin/land/final5` = `8c4d8e04f` · **Worktree:** `/tmp/wt-dsr` · **Branch:** `lane/demo-sample-removal`.

## LOG

```jsonl
{"t": "2026-12-16T15:19:02-05:00", "stamp": "derived", "why": "lane start"}
{"t": null, "stamp": "none", "cmd": "npx vitest --run EditionPage.render.test.ts editions.test.ts brief-rail.render.test.ts reader.render.test.ts", "exit": 0, "why": "baseline 4 files / 79 tests"}
{"t": null, "stamp": "none", "cmd": "npx playwright test src/routes/papers/edition.e2e.ts src/routes/papers/edition.api.e2e.ts", "exit": 0, "why": "baseline 35 passed (13.9 s)"}
{"t": null, "stamp": "none", "cmd": "npx playwright test (11 fixture-slug specs)", "exit": 1, "why": "CORRECTED in pass2: the full 11-spec run is 107 passed, 4 failed, 1 skipped; the same 4 fail at 8c4d8e04f (not 59 passed / 2 base-red)"}
{"t": null, "stamp": "none", "cmd": "npm run check", "exit": 0, "why": "svelte-check 0 errors, 3 pre-existing warnings"}
{"t": null, "stamp": "none", "cmd": "npx vitest --run", "exit": 0, "why": "after: 171 files / 1705 tests"}
{"t": null, "stamp": "none", "cmd": "npx playwright test --grep @smoke", "exit": 0, "why": "11 passed"}
{"t": null, "stamp": "none", "cmd": "make check-sizes-changed BASE=8c4d8e04f", "exit": 0, "why": "0 over budget; check_sizes.py 438/439"}
{"t": null, "stamp": "none", "cmd": "make verify-static-delta BASE=8c4d8e04f", "exit": 0, "why": "0 introduced / 0 pre-existing"}
{"t": null, "stamp": "none", "cmd": "uv run python scripts/verify_changed.py --base 8c4d8e04f --plan", "exit": 0, "why": "routes to whole suite (config change + orphan deletion); not started in a lane per HEAD"}
{"t": null, "stamp": "none", "cmd": "uv run python scripts/rederive.py", "exit": 0, "why": "census 439->438, orphan_lines 38587->38586; walls green at fbee434fa"}
{"t": null, "stamp": "none", "cmd": "make tip-audit ARGS=--require-tip", "exit": 0, "why": "65/65 checks, 0 red, 0 of 4 stale"}
```

## 1. The premise the brief missed

Deleting the `SAMPLE_EDITIONS` flag did not only break `edition.e2e.ts` (24 cases). The same branch served
`FIXTURES` slugs `placed`, `contract`, `columns`, `wideline`, `compact`, `looks` to ~12 Playwright specs and
the whole twelve-file notebook suite (`tests/notebook/support.ts` opened `/papers/placed/editions/45`).
Deleting the flag literally would have killed live legacy-reader coverage on this tree (the legacy page is
still live here; `edition.curated.e2e.ts:135` keeps it as its negative control), so I moved the fixture
serving into the stand-in API instead of deleting those specs.

## 2. What was done

- **Deleted:** `DEMO`/`QUIET`/`LIMITED` and their `FIXTURES` entries in `frontend/src/lib/server/fixtures.ts`;
  the `SAMPLE_EDITIONS` branch + doc comment + `shiftDay` in `editions.ts`; the flag from all three
  Playwright configs and `Makefile:652`; the sample-mode `describe` in `editions.test.ts`; `backend/_beat_demo.py`,
  `frontend/src/lib/curated/fixtures/beat-demo.json` (333 KB) and its `check_sizes.py:93` EXEMPT row;
  the two plan fixtures were deleted here but **restored in pass2** (they have tracked readers, sec 3).
- **Fixtures now served by `frontend/tests/fake-api.mjs`:** Node 26 imports the TS fixture module (JSON imports
  carry `with { type: "json" }`), an Edition→DTO adapter restates `adapt.ts` in reverse, and each remaining
  slug answers list + detail under `fixture-<slug>`. `DETAILS` holds them so reads/plan routes behave.
- **`edition.e2e.ts`:** repointed from `/papers/demo/editions/42` etc. to `/papers/<PROFILE>/editions/2`
  (the stored API edition); 24 cases → 19. Deleted 5 demo-only cases (X/Twitter notice, why/left-out/newer
  link, quiet day, partial edition, duplicate unknown-edition 404) and narrowed "Finish issue and Regenerate"
  to Finish issue (API fixture has no Regenerate form).
- **Found by the port — real adapter gap fixed in `adapt.ts:displayFrom`:** `display.label`,
  `display.brief.compact` and `display.presented_as` were dropped although the composer writes them and
  `page.ts`/`PlacedSheet.svelte`/`why.ts` read them. This is why `compact-brief.e2e.ts` first failed through
  the API path; after the fix only its pre-existing slack assertion fails (same at base).

## 3. Decisions

- **`plan_demo.json` / `plan_artpaper.json`: restored in pass2 (was wrong to delete).** The literal grep for
  `plan_demo` missed `plan_of()`'s f-string at `backend/tests/page_air.py:61` (`FIXTURES / f"plan_{name}.json"`),
  which `test_curated_measure_cells.py`, `test_curated_page_air.py` and `test_curated_page_air_measured.py`
  read. Deleting them made those modules 8 failed / 5 passed at the lane tip; restored from `8c4d8e04f`
  they are 13 passed again. ADR-0127's numbers were a separate reading from these snapshots.
- **Provenance lines left:** `backend/app/services/picture_facts_store.py:7`, two backend test docstrings
  and `docs/adr/0127` say "the demo paper" meaning the real measured paper behind ADR-0127, and
  `evidence/e2e-triage.md` rows 12–14 record a 3660b1e70 triage of the old spec. Not the sample-edition
  demo; left as history and reported.
- **`docs/mockups/**`** left (out of scope per brief).

## 4. Base reds, reproduced

The full 11-spec fixture-slug census (corrected in pass2) is **107 passed, 4 failed, 1 skipped** at the
lane tip, and the same 4 fail at `8c4d8e04f` (base run 106 passed, 5 failed, 1 skipped; the extra
`tests/magazine-motion.e2e.ts:99` is a load flake — 12 passed alone at base):

- `tests/compact-brief.e2e.ts:8:1` — the brief neither overflows nor empties a page row (`entry.slack`)
- `tests/page-geometry.e2e.ts:40:1` — `A1 front:2..5: content is 2px taller than its cell`
- `tests/reader.e2e.ts:108:1` — the momentum that closes the reader does not turn a page behind it
- `tests/reader.e2e.ts:1045:1` — `[Memory2]` the article offers a quiet "Not this one" (`:1046` at base)

Not caused by this lane.

## 5. What could not be run

`make verify-changed BASE=8c4d8e04f` routes to the whole suite (`make verify-fast` + `make tests-fe`) because
the diff changes Playwright configs and deletes an unreferenced Python file; `--plan` prints exactly that.
HEAD.md forbids starting verify-fast/full in a lane, so it was not started; the scoped pieces it would run
were run directly (full vitest, svelte-check, @smoke, the touched/affected Playwright specs, static delta,
check_sizes, rederive, tip-audit). `make bombadil-sources` (Makefile:652 edit) was not run (nightly trial).

## 6. Three lines for the next lane

- `SAMPLE_EDITIONS` is gone; fixture slugs are served by `tests/fake-api.mjs` via `FIXTURES` in `fixtures.ts`.
- A fixture edit is one source: `fixtures.ts` — the stand-in converts it; keep `adapt.ts:displayFrom`
  able to round-trip any field you add (it now carries label/compact/presented_as).
- `fixtures.ts`'s JSON imports use `with { type: "json" }` so plain Node 26 can import it; keep that.


## 10. Tools I did not use, and why

**Recorded after the fact from this log's own commands.** A verb the log never mentions is
marked unknown: the log cannot tell whether that verb was unneeded or simply unrecorded.

- `make find` — `not_known`: this row was derived from the log's own commands after the lane closed
- `make explain` — `not_known`: this row was derived from the log's own commands after the lane closed
- `make cost` — `not_known`: this row was derived from the log's own commands after the lane closed
- `make verdict` — `not_known`: this row was derived from the log's own commands after the lane closed
- `make lanes` — `not_known`: this row was derived from the log's own commands after the lane closed
