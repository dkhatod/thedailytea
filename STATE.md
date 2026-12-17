# Lane `land-train-derive-docs` — state

The three doc writers exist and `rederive.py` runs them: ADR index + concepts ledger before the
census (their bytes are consumer counts), `projection_quotes.py` after it (reads `census.json`).
`docs/adr/README.md`, `docs/concepts.md`, `docs/projection-layer-design.md` and `scripts/view.py`
are in `land_train.DERIVED` via `rederive.DOC_PINS`.

Next commands: `uv run python scripts/rederive.py`; `make tip-audit ARGS=--require-tip`;
`uv run python scripts/projection_quotes.py --check`; then `make verify-changed BASE=34d5c55b4`.
Open question: none blocking; classification measured 14 of 45 trainable (+docs), 31 keep a source
conflict (6 lanes only `size_budgets.json` / `test_check_sizes_write_tree.py`).
Last thing that worked: real train integration in `test_land_train_derived_docs.py` (4 derived
conflicts resolved, `test_projection_census` green, `concepts.py --check`, `adr_index.py --check`).
