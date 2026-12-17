# Lane `land-train-derive-docs` — state

WIP: the three doc writers exist and rederive runs them;
`docs/concepts.md` / `docs/adr/README.md` / `docs/projection-layer-design.md` + `scripts/view.py`
pins are in `land_train.DERIVED` via `rederive.DOC_PINS`. Still to do: owning tests
(`test_projection_quotes.py`, `test_land_train_derived_docs.py`, `test_rederive_docs.py`),
HOWTO-tooling doc, QUEUE-PLAN measurement, worklog.

Next command: `uv run python scripts/rederive.py` then the three writer tests.
Open question: none blocking; classification measured at 14/45 trainable (+docs), 31 lanes keep a
source conflict, many on `scripts/tests/test_check_sizes_write_tree.py` / `size_budgets.json`.
Last thing that worked: `rederive.py` green (214 lines), `projection_quotes.py --check` green.
