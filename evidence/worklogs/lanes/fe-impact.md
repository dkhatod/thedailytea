# Lane fe-impact — frontend tests in impact-based selection

**Goal beyond the goal:** a Svelte/TS change must select the tests that exercise it, and a frontend
change the rule cannot attribute must never read as "nothing to run". The gate had one honest rule
for python and silently nothing for the frontend's 171 vitest files / 62 Playwright e2e files.

## Measured layout (16 Dec, `cb5ccbd8b`)

- `frontend/src/routes`: 30 `*.e2e.ts` in 8 route dirs — home 11, sources 7, papers 7, routes root 1
  (`page.svelte.e2e.ts`), archive/login/profile/recipes 1 each.
- `frontend/tests`: 32 `*.e2e.ts`; total 62 Playwright files (441 tests).
- 171 vitest `*.test.ts` (1708 tests) colocated under `frontend/src/**`; vite.config.ts declares one
  project (`server`, node) with `include: ['src/**/*.{test,spec}.{js,ts}']`.

## Timings (measured)

| path | command | result | wall |
|---|---|---|---|
| vitest suite (fallback) | `frontend/node_modules/.bin/vitest --run` | 171 files, 1708 passed | 7.0 s |
| playwright smoke (fallback) | `playwright test --grep @smoke` | 11 passed | 16.3 s |
| vitest relation | `vitest list --changed <base> --filesOnly` | 4 files for `src/lib/paper/types.ts` | 0.8 s |
| selected archive e2e + unit | `make tests-fe FILES="…archive.e2e.ts …archive.test.ts"` | 6 playwright + vitest green | 16.0 s |
| route change plan (`--plan`) | home `+page.svelte` | 11 colocated e2e + `home.test.ts` = 12 files | ~4 s incl. python closure |
| shared component | `src/lib/weather/WeatherPanel.svelte` | vitest names 0 -> fallback `make tests-fe` | ~4 s |
| asset/css change | `src/routes/home/DeliveryScene.css` | no frontend selection (static stage only) | ~4 s |

## Rule chosen (all in `scripts/impact_frontend.py`, same `Selection` shape, `runner="frontend"`)

1. **colocated e2e** — change under `frontend/src/routes/<route>/` selects `*.e2e.ts` in that route
   dir (route = first segment under `routes/`; root files map to `routes/*.e2e.ts`).
2. **vitest related** — `vitest list --changed <base> --filesOnly` from `frontend/` is vitest 5.1.2's
   own relation (checked, not assumed: `--changed` exists and works; `vitest related` runs tests so
   `list --changed --filesOnly` is the selection-only form). A changed test file runs itself.
3. **fallback** — any source file neither rule attributes, a failed/missing vitest, or a frontend
   config change returns `fallback` -> `make tests-fe` (vitest suite + `@smoke` playwright), never an
   empty pass. Docs/CSS select nothing (like a python doc-only branch).
4. `make tests-fe` runs `vitest --run` on `*.test.ts` and `playwright test` on `*.e2e.ts`; no FILES
   is the floor. `verify-changed` runs both `Selection`s (python `make tests`, frontend `make
   tests-fe`), and `--plan` prints both.

## Red first

`scripts/tests/test_impact_frontend.py` was written first and failed collection (`ImportError:
cannot import name 'impact_frontend'`) — the tree had no frontend attribution at all. Green after
implementation: 6 passed. `test_verify_changed.py` gained three frontend tests (selected, fallback,
plan) and all 565 owning tests pass.

## Limits stated

- `vitest list --changed` runs once for the whole change set: two unrelated source edits are
  attributed together (one reaching tests places the other).
- Route e2e is per top-level route directory: nested route changes select their top route's e2e set
  (a superset).
- `frontend/src/routes/register/+page.svelte` has no e2e/vitest test today; it falls back.
- `scripts/explain_non_gates.py` carries the `tests-fe` non-gate classification (parity wall 76).

## Census / walls after the new module

- `scripts/impact_frontend.py` is a live module (imported by `verify_changed`): reachable pin
  `live` 288 -> 289 (`scripts/reachable_pins.json`); census re-derived
  (`uv run python evidence/projection/census.py`): explain targets 107 -> 108, non-gate 69 -> 70,
  explain consumer total 80 -> 81 / docs 11 -> 12, scenarios paths 123 -> 124, `impact.py` 538 -> 543 L,
  `verify_changed.py` 296 -> 335 L, explain map 18 243 -> 18 253 B; doc and `scripts/view.py`
  baseline updated to match.
- Added `tests-fe` non-gate + provenance rows (`explain_non_gates.py`, `explain_provenance.py`) and
  three sabotage catalogue mutations for the new verify-changed guards (sabotage 41/41 BITE).
- Walls re-read at `1eb2de283`: sabotage 41/41, knob-proofs 17/17, scenarios 49 cases, parity 76.

## Pass 2 — sweep test, fallback cost, rebase onto land/final5 (16 Dec)

- **Sweep test** `test_every_tracked_frontend_input_selects_tests_or_a_named_fallback` walks the real
  tracked tree (611 source files under `frontend/src` + `frontend/tests`, 6 configs under
  `frontend/`), calls `impact_frontend.select` with vitest injected empty, and requires tests or a
  fallback naming the file (mutual exclusion too). CSS/docs/assets excluded by suffix. Red with the
  `unplaced` + `not tests` guards removed; green at tip (7 tests, 0.9 s).
- **Fallback cost in words**: docstring, Makefile `tests-fe` comment, `explain_non_gates.py` row all
  state vitest ~7 s + 11 `@smoke` ~16 s (~23 s); floor measured 21.4 s, 11 smokes 14.5 s.
- **Minor**: Makefile `unit` grep now `\.(test|spec)\.(ts|js)$` matching `_VITEST_SUFFIXES`/`_universe`.
- **Rebase onto `97479997c`**: 6 conflict files resolved honestly; census/reachable/EXPECTED/doc/
  view baseline re-derived on the merged tree (universe 94, EXPECTED 170, live 292, map 18 261 B,
  catalogue 109/71, consumers explain/tip-audit corrected, impact.py 543, verify_changed 335, 63 checks).
  Both walls re-signed at the rebased tip: 63/63 tip-audit, 0 stale, tree clean.

## 10. Tools I did not use, and why

**Recorded after the fact from this log's own commands.** A verb the log never mentions is
marked unknown: the log cannot tell whether that verb was unneeded or simply unrecorded.

- `make find` — `not_known`: this row was derived from the log's own commands after the lane closed
- `make explain` — `not_known`: this row was derived from the log's own commands after the lane closed
- `make cost` — `not_known`: this row was derived from the log's own commands after the lane closed
- `make verdict` — `not_known`: this row was derived from the log's own commands after the lane closed
- `make lanes` — `not_known`: this row was derived from the log's own commands after the lane closed

## LOG

No block was written while the lane ran; the log above is prose. The opening row is stamped
derived from the commit that first added this log, which is a real anchor and not a
remembered clock; the command row is stamped `none` because the log records no clock for it.

```jsonl
{"t": "2026-12-16T11:09:15-05:00", "stamp": "derived", "why": "lane start"}
{"t": null, "stamp": "none", "cmd": "pytest scripts/tests/test_impact_frontend.py", "exit": 0, "why": "6 passed after the red-first file failed collection"}
```
