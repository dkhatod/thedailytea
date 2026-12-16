# STATE — lane/fe-impact

**Base:** `cb5ccbd8b` (`land/final5`). **HEAD:** see `git log -1`. **Unpushed.**

**What changed.** Wired frontend tests into impact-based selection: `scripts/impact_frontend.py`
returns the same `Selection` shape (`runner="frontend"`) for Svelte/TS changes; `verify_changed.py`
runs python and frontend selections side by side (`make tests-fe FILES=…`) and `--plan` prints both;
Makefile target `tests-fe` runs vitest files then playwright files, or with no FILES the frontend
floor (vitest suite + 11 `@smoke` playwright tests).

**Measured layout (16 Dec):** 30 `*.e2e.ts` under `frontend/src/routes` (8 dirs: home 11, sources 7,
papers 7, routes root 1, archive/login/profile/recipes 1 each), 32 `*.e2e.ts` under `frontend/tests`
(62 total), 171 vitest `*.test.ts` (1708 tests). Timings: `vitest --run` 7.0 s; `vitest list
--changed origin/land/final5 --filesOnly` 0.8 s (4 files for `src/lib/paper/types.ts`); `playwright
test --grep @smoke` 16.3 s (11 passed); `make tests-fe` archive selection (1 e2e + 1 vitest) 16.0 s.

**Verified:**

    uv run pytest scripts/tests/test_impact_frontend.py scripts/tests/test_impact_base.py \
        scripts/tests/test_verify_changed.py harness/tests/test_visibility*.py -q   # 565 passed, 1 skipped
    uv run pytest scripts/tests/test_explain_targets.py scripts/tests/test_static_argv_parity.py \
        harness/tests/test_selftest.py harness/tests/test_primitive_duplication.py -q  # 89 passed (parity trio 76 in the trio)
    make verify-static-changed BASE=HEAD   # green, 6 files, ruff/format/pyrefly/vocabulary 0 red
    uv run python scripts/check_sizes.py --changed HEAD  # 6 files, 0 over budget, 0 over ceiling
    make verify-changed BASE=cb5ccbd8b     # see report
    make walls-refresh  # signed at 1eb2de283: sabotage 41/41, knob-proofs 17/17, scenarios 49 cases, parity 76
    make tip-audit ARGS=--require-tip  # 63/63 checks, 0 red, 0 stale, tree clean
    uv run pytest scripts/tests/test_projection_census.py scripts/tests/test_view.py -q  # 39 passed, 1 skipped (dirty)
    uv run python scripts/reachable.py --check  # live 289 = pinned

**Known gap:** `vitest list --changed` is asked once for the change set (not per file); a route change
selects its route directory's e2e files (top segment under `routes/`), a superset by design.
