# Subsystem: curated contracts — the shapes every stage shares

Last verified against: 5456e9172 (2026-12-17)
Relevant code: `backend/app/curated/contracts/`

## Key contract/invariants
- This stage owns the shared shapes; the enforceable boundary is `pyproject.toml` `[tool.importlinter]` (`The curated contracts stand alone`), read there, never restated here.
- A choice's reason type is `backend/app/curated/contracts/common.py::Reason`; a failure is `backend/app/curated/errors.py::Refusal`.
- The live stage contract is `docs/composition-engine.md`; `docs/adr/0088-the-curated-engine.md` is the decision record; `docs/curated-edition-design.md` is a November proposal, not a contract.
- A style row is designer data under `backend/app/curated/styles/`, not code (`AGENTS.md` owns that rule).

## Call/data flow
- `backend/app/curated/facts/`, `backend/app/curated/editor/` and `backend/app/curated/flow/` import these shapes; `docs/agent-context/README.md` routes the sibling stages.

## Tests and commands
- `uv run lint-imports` — the curated import contracts.
- `uv run pytest backend/tests/test_curated_naming.py -q` — the placement ratchets.
- `make verify-changed BASE=<integration-ref>` — the tests the diff owns.

## Known risks or uncertainty
- Renames and splits wait for the land queue; see `docs/agent-context/README.md` ("Deferred until the land queue drains").
- A contract change is a decision: amend `docs/adr/0088-the-curated-engine.md` and raise the schema version named in `backend/app/curated/contracts/common.py::SCHEMA_VERSION`.
