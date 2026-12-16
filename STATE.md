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
