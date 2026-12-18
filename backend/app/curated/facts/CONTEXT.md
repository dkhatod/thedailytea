# Subsystem: curated facts — read one stored item into the contracts

Last verified against: 5456e9172 (2026-12-17)
Relevant code: `backend/app/curated/facts/`

## Key contract/invariants
- The facts stage reads a stored payload and states the contracts; the enforceable boundary is `pyproject.toml` `[tool.importlinter]` (`The curated facts import only the contracts`), read there, never restated here.
- A failure is `backend/app/curated/errors.py::Refusal`.
- The live stage contract is `docs/composition-engine.md`; `docs/adr/0088-the-curated-engine.md` is the decision record; `docs/curated-edition-design.md` is a November proposal, not a contract.

## Call/data flow
- `backend/app/services/curated_compose.py` owns the product path: a paper's scoped pool -> `backend/app/curated/facts/build.py::build_facts` -> `backend/app/curated/editor/` -> `backend/app/curated/flow/book.py::compose` -> `backend/app/curated/critic/`.
- `backend/app/services/curated_compose.py` hands the stage its payload; the import contract named above is the enforceable boundary, not a prose rule here.

## Tests and commands
- `uv run lint-imports` — the curated import contracts.
- `uv run pytest backend/tests/test_curated_book.py backend/tests/test_curated_compose_plans.py -q` — the stage's seam check in `harness/harness.toml`.
- `make verify-changed BASE=<integration-ref>` — the tests the diff owns.

## Known risks or uncertainty
- A measured constant in Python is a gap, not a precedent; check `docs/composition-engine-gaps.md` before adding one.
- `backend/app/curated/facts/once.py` and the memo/cache family are deferred; see `docs/agent-context/README.md`.
