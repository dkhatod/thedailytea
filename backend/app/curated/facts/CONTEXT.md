# Subsystem: curated facts — read one stored item into the contracts

Last verified against: 1d0bc215d (2026-12-23)
Relevant code: `backend/app/curated/facts/`

## Key contract/invariants
- This stage reads a stored payload into the contracts; the boundary is `pyproject.toml` `[tool.importlinter]` (`The curated facts import only the contracts`), read there.
- A failure is `backend/app/curated/errors.py::Refusal`.
- The live contract is `docs/composition-engine.md`; earlier design records live in the archive.

## Call/data flow
- `backend/app/services/curated_compose.py` owns the product path: scoped pool -> `backend/app/curated/facts/build.py::build_facts` -> `backend/app/curated/editor/` -> `backend/app/curated/flow/book.py::compose` -> `backend/app/curated/critic/`.
- The service hands the stage its payload; the import contract above is the boundary.

## Tests and commands
- `uv run lint-imports` — the curated import contracts.
- `uv run pytest backend/tests/test_curated_book.py backend/tests/test_curated_compose_plans.py -q` — the stage's seam check (`harness/harness.toml`).
- `make verify-changed BASE=<integration-ref>` — the tests the diff owns.

## Known risks or uncertainty
- A measured Python constant is a gap, not a precedent; check `docs/composition-engine-decisions.md` first.
- `backend/app/curated/facts/once.py` memoizes per item; shared memo and fanout live in `backend/app/curated/runtime/`.
