# Lane surface-prune — state

Deleted the two pinned orphans (`scripts/check_page_contract.py`, `scripts/gen_font_metrics.py`), folded
`reel-warm`/`reel-serve` into `reel` (`REEL_MODE`), folded `faces` into `faces-check` (`FACES_WRITE=1`),
and deleted the `dead-names` target (the sweep gates in `verify-fast` via
`backend/tests/test_composition_dead_names.py`). Dropped live candidates: `reel-loop` (documented designer
workflow), `reel-tests` (gate pinned by `scripts/tests/test_explain_targets.py`), `lake` (typed 68 briefs /
42 worklogs), `schema-doc` (documented generator of `docs/schema.md`).
Next command: `uv run python scripts/rederive.py` on the committed tree, then `make tip-audit ARGS=--require-tip`.
