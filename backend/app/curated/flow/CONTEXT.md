# Subsystem: curated flow — pour pages from an editorial plan

Last verified against: 5456e9172 (2026-12-17)
Relevant code: `backend/app/curated/flow/`

## Key contract/invariants
- Pours with the typesetter; boundary is `pyproject.toml` `[tool.importlinter]` (`The curated flow pours with the typesetter only`), read there.
- Placement ratchets live in `backend/tests/test_curated_naming.py`.
- A failure is `backend/app/curated/errors.py::Refusal`; the live contract is `docs/composition-engine.md`; `docs/adr/0088-the-curated-engine.md` is the record.
- Style rows are designer data (`backend/app/curated/styles/`), not code (`AGENTS.md`).

## Call/data flow
- `backend/app/services/curated_compose.py` owns the product path: `backend/app/curated/editor/` -> `backend/app/curated/flow/book.py::compose` per frame -> `backend/app/curated/critic/`; `backend/app/curated/probes/` holds fixtures, not shipping code.
- Sub-roles (`backend/app/curated/flow/`): pour placement, settle settlement/arrangement search, pages page-end/furniture, measure text/block measurement; `book.py` orchestrates.

## Tests and commands
- `uv run lint-imports` — the curated import contracts.
- `uv run pytest backend/tests/test_curated_book.py backend/tests/test_curated_compose_plans.py -q` — stage seam check (`harness/harness.toml`).
- `make verify-changed BASE=<integration-ref>` — the tests the diff owns.

## Known risks or uncertainty
- A measured Python constant is a gap, not a precedent; check `docs/composition-engine-gaps.md` first.
