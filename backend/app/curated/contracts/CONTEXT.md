# Subsystem: curated contracts — the shapes every stage shares

Last verified against: 5456e9172 (2026-12-17)
Relevant code: `backend/app/curated/contracts/`

## Key contract/invariants
- This stage owns the shared shapes; the enforceable boundary is `pyproject.toml` `[tool.importlinter]` (`The curated contracts stand alone`), read there.
- A choice's reason type is `backend/app/curated/contracts/common.py::Reason`; a failure is `backend/app/curated/errors.py::Refusal`.
- The live stage contract is `docs/composition-engine.md`; earlier design records live in the archive.
- `edition_response.py` owns the versioned edition API response DTOs (`x-contract=edition-response`, `x-contract-version`); `app.schemas.edition_*` only re-export them and OpenAPI/client project them.
- Style rows are designer data under `backend/app/curated/styles/`, not code (`AGENTS.md`).

## Call/data flow
- `backend/app/curated/facts/`, `backend/app/curated/editor/` and `backend/app/curated/flow/` import these shapes; `docs/agent-context/README.md` routes the sibling stages.

## Tests and commands
- `uv run lint-imports` — the curated import contracts.
- `uv run pytest backend/tests/test_curated_naming.py -q` — the placement ratchets.
- `make verify-changed BASE=<integration-ref>` — the tests the diff owns.

## Known risks or uncertainty
- Renames and splits wait for the land queue; see `docs/agent-context/README.md` ("Deferred until the land queue drains").
- A contract change updates `docs/composition-engine.md` and raises the schema version named in `backend/app/curated/contracts/common.py::SCHEMA_VERSION`.
