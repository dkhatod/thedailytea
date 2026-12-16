# STATE — lane/knob-rename

**Base:** `origin/land/final5` `fbd312df5` (fetched at lane start). **Branch:** `lane/knob-rename`.
**Unpushed, unmerged.**

## What this lane does

Owner decision (16 Dec): rename the word `knob` -> `parameter` in living code, docs and the wall.
Token map: `AccentKnobs` -> `AccentParameters`; `knobs` -> `parameters`; `knob` -> `parameter`;
`knob-proofs` -> `parameter-proofs`; `NEUTRAL_KNOB` -> `NEUTRAL_PARAMETER`; all files named
`*knob*` renamed to `*parameter*` (`scripts/knob_proofs.py` -> `scripts/parameter_proofs.py`,
`knob_inputs*.py` -> `parameter_inputs*.py`, `harness/knob_proofs.toml` ->
`harness/parameter_proofs.toml`, five backend `*_env_knob.py` / `*_knob.py` tests,
`harness/tests/test_knob_guards.py`, `scripts/tests/test_knob_proofs.py`).

**Left untouched (historical records):** `docs/adr/*` (10 files), `docs/archive/*` (1),
`evidence/worklogs/lanes/*.md` (8), `evidence/reds.jsonl` (1).

**Next command:** re-derive (`uv run python scripts/rederive.py`), commit clean, then
`make walls-refresh`, then `make tip-audit ARGS=--require-tip`.

**Last thing that worked:** mechanical rename applied (188 files) + 11 git mv; `git grep -i knob`
shows only the historical leftovers.
