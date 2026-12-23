# Subsystem: tools — the product test-visibility tool

Last verified against: 1d0bc215d (2026-12-23)
Relevant code: `tools/test_visibility/` · `tools/observe` · `scripts/verdict.py`

## Key contract/invariants
- `tools/test_visibility/` owns the lake reader, reports and obligations; `tools/observe` is the observable runner. `docs/testing-visibility.md` owns the task contract and limits; `docs/test-value.md` owns test-worth classification.
- Configuration is data in `pyproject.toml` `[tool.tdt.visibility]` and `[tool.tdt.obligations]`; malformed config refuses with `tools/test_visibility/config.py::ConfigError`.
- Absence is not a zero: an absent signal prints its reason and exits 2.

## Call/data flow
- `Makefile::test-visible` runs `tools/observe`; `tools/test_visibility/cli.py::main` dispatches the owner commands, and `scripts/verify_changed.py` consumes the obligations data behind `make verify-changed`.

## Tests and commands
- `uv run pytest tools/test_visibility/tests/test_visibility_schema.py tools/test_visibility/tests/test_observer.py -q`
- `make test-visible`

## Known risks or uncertainty
- Reports read the lake and never run tests; a receipt is only as current as its sha. `docs/testing-visibility.md` owns the lake and report contracts.
