# STATE — lane/config-explain

**Base:** `827547202` (`land/final5` when the worktree was cut). **HEAD:** see `git log -1`.
**Unpushed.**

**Next command:** the feature and the harness wiring are green; the remaining work is the second
`make walls-refresh` after the selftest/pin commit, then `make tip-audit ARGS=--require-tip`.

**What changed.**

- `scripts/config_explain.py` (new, 208 lines): reads `Settings.model_fields` without constructing
  `Settings`; prints key · default · type · what it changes · source; `--key <name>` prints one key
  plus its env vars; exits 0 table printed (`MISSING` report), 1 unknown key, 2 `NOT MEASURED` on
  an unreadable model.
- `Makefile`: `make config` and `make config KEY=<name>` targets, classified as a lane non-gate in
  `scripts/explain_non_gates_lane.py`.
- `scripts/tests/test_config_explain.py` (11 tests, red-before) exercising the table, one key, env
  vars, the required-fields labels, the `MISSING` path on a fake model, the credential-free run,
  and exit 2 on a broken model import.
- `harness/selftest.toml`: `config` instrument row (`make config KEY=edition_pages_max` valid,
  `KEY=no-such-setting` refuses).
- `scripts/reachable_pins.json`: live 284 → 285 (the new module is reached by its test and recipe).
- `scripts/tests/suppression_ratchet.py`: pre-existing raw `subprocess.run` replaced by
  `harness.core.proc.run`, turning the parity wall green.

**Measured.** 30 Settings keys · 29 with a field description · 1 MISSING (`max_avatar_bytes`) ·
28 defaults · 2 required. 87 passed across the config test, `test_static_argv_parity`,
`test_selftest`, `test_primitive_duplication`; 11 in `test_config_explain.py`. ruff/format/pyrefly
0 on changed files; `check_sizes --changed land/final5`: 0 over budget, 0 over ceiling.

**Open questions for the owner.**

1. `max_avatar_bytes` has no description because `backend/app/config.py` is at 398/398 lines; the
   truthful sentence (consumer `backend/app/api/v1/account.py:124`) is listed in `make config`'s
   `MISSING` line rather than added.
2. The first commit `987511bc0` predates the `lane-start`/STATE.md rule (the brief header did not
   carry the pointer until mid-task); the second commit carries this state and the work log.

## Pass 2 (blind review fixes, rebased onto land/final5 ec681a919)

- Rebased onto `land/final5` (first `5b03b700f`, then `ec681a919` as other lanes landed): resolved
  the generated `scripts/tip_stamps.json` conflicts by re-reading the walls; `Makefile` keeps both
  the `view` and `config` targets.
- `scripts/explain_provenance.py`: added `Provenance("config", "none", 1, "gate:selftest")`.
- `scripts/config_explain.py`: `_env_names` now prints only the env names pydantic-settings
  really reads (`validation_alias`/`alias`/field name, `validate_by_name=True`): `EDITION_PAGES_MAX`
  only, `PERFORMANCE_DIR, TDT_PERFORMANCE_DIR` for the alias field, `SECRETS_KEY` only; the test
  locks this against the constructed `Settings`.
- `evidence/projection/census.py`: `config_explain.py` classed `view` (`settings_model` IR) in a
  new `config` view group; census re-derived and `docs/projection-layer-design.md` numbers updated
  (94 universe / 86 orphans / 23 views / 13 groups / 108 targets / 70 non-gates).
- `scripts/reachable_pins.json`: live 285 -> 286 after the rebase.
- Parity wall addition (item 4) measured and **not** taken: adding
  `test_explain_provenance.py` grows the wall's input set 39 -> 67 (and with
  `test_projection_census.py`, 39 -> 80, pulling in docs/evidence and `pyproject.toml`), the same
  closure-growth trap `tip_audit.py`'s docstring rejects for `test_static_argv_parity.py`.
- Base reds still present at `land/final5` `ec681a919` (not ours): parity wall fails
  `test_a_suppression_is_the_house_pattern_or_carries_a_reason` (2 `# type: ignore` in
  `scripts/tests/test_view.py` have no `pyrefly_suppressions.toml` rows), and
  `test_view.py::test_walls_clean_page_equals_the_recorded_baseline` (tip-audit prints 407 B vs
  recorded 409 B; reproduced on a clean `land/final5` worktree).
- `make walls-refresh` at `0de8aa2cb`: sabotage green 38/38, knob-proofs 17/17, scenarios 49
  cases, parity red read (base red above); `make tip-audit ARGS=--require-tip` 60/60, 0 stale,
  exit 0; `report.py --check` green; ruff/format/pyrefly 0; `check_sizes --changed land/final5`
  0 over budget/ceiling.
