# STATE — lane/fe-impact (pass 2)

**Base:** rebased onto `origin/land/final5` = `97479997c` (merge lane/reorg-paths). **Unpushed.**

**Pass 2 added.** (1) The invariant sweep test in `scripts/tests/test_impact_frontend.py`: walks all
611 tracked `frontend/src` + `frontend/tests` source files and 6 `frontend/` configs (617 walked;
CSS/docs/static excluded by suffix), feeds each to `impact_frontend.select` with vitest injected
empty, and asserts tests or a named fallback naming the file — red with the `unplaced` + `not tests`
guards removed, green at tip (7 passed, 0.9 s). (2) Fallback cost written in shipped words:
`impact_frontend.py` docstring, Makefile `tests-fe` comment, `explain_non_gates.py` row — vitest
~7 s + 11 `@smoke` ~16 s (~23 s measured; floor ran 21.4 s, 11 @smoke passed 14.5 s, exit 0).
(3) Makefile `unit` grep aligned to `\.(test|spec)\.(ts|js)$` with `_VITEST_SUFFIXES`/`_universe`.

**Rebase conflicts resolved (6 files).** `STATE.md` (lane-owned), `scripts/tip_stamps.json`
(re-signed at rebased tip), `scripts/view.py` baseline (`full_budget_bytes` 18 261),
`evidence/projection/census.json`, `scripts/reachable_pins.json`, `docs/projection-layer-design.md`
(re-derived: universe 94, EXPECTED 170, reachable live 292, explain catalogue 109 targets / 71
non-gate, consumers explain 83/12, tip-audit 47/3/10, scenarios paths 125, `impact.py` 543 L,
`verify_changed.py` 335 L, 63 checks, explain map 18 261 B).

**Verified at tip:**

    uv run pytest scripts/tests/test_impact_frontend.py scripts/tests/test_verify_changed.py \
        scripts/tests/test_impact_base.py scripts/tests/test_explain_targets.py \
        scripts/tests/test_script_cli_imports.py scripts/tests/test_reachable.py \
        scripts/tests/test_projection_census.py scripts/tests/test_view.py -q   # 112 passed
    uv run pytest scripts/tests/test_static_argv_parity.py harness/tests/test_selftest.py \
        harness/tests/test_primitive_duplication.py -q   # parity trio 76 passed
    make verify-static-changed BASE=origin/land/final5   # green, 13 files, ruff/format/pyrefly/vocab 0 red
    uv run python scripts/check_sizes.py --changed origin/land/final5   # 0 over budget, census 929 debt
    make tests-fe   # floor: vitest suite + 11 @smoke passed, exit 0, 21.4 s
    make tip-audit ARGS=--require-tip   # 63/63 checks, 0 red, 0 of 4 stale, tree clean

**Known gap:** `vitest list --changed` is asked once per change set; route e2e is per top route dir.
