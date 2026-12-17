# Subsystem: curated flow — pour pages from an editorial plan

Last verified against: 5456e9172 (2026-12-17)
Relevant code: `backend/app/curated/flow/`

## Key contract/invariants
- The flow stage pours with the typesetter; the enforceable boundary is `pyproject.toml` `[tool.importlinter]` (`The curated flow pours with the typesetter only`), read there, never restated here.
- Placement ratchets — duplicate stems, private `app.core` names, stage rows — live in `backend/tests/test_curated_naming.py`.
- A failure is `backend/app/curated/errors.py::Refusal`; the live stage contract is `docs/composition-engine.md`, and `docs/adr/0088-the-curated-engine.md` is the decision record.
- A style row is designer data under `backend/app/curated/styles/`, not code (`AGENTS.md` owns that rule).

## Call/data flow
- `backend/app/services/curated_compose.py` owns the product path: `backend/app/curated/editor/` -> `backend/app/curated/flow/book.py::compose` per declared frame -> `backend/app/curated/critic/`; `backend/app/curated/dev/` holds fixtures, not shipping behaviour.

## Tests and commands
- `uv run lint-imports` — the curated import contracts.
- `uv run pytest backend/tests/test_curated_book.py backend/tests/test_curated_compose_plans.py -q` — the stage's seam check in `harness/harness.toml`.
- `make verify-changed BASE=<integration-ref>` — the tests the diff owns.

## Known risks or uncertainty
- The stage is the largest in the engine and names some files after shapes rather than roles; splitting and renames wait for the land queue (`docs/agent-context/README.md`).
- A measured constant in Python is a gap, not a precedent; check `docs/composition-engine-gaps.md` before adding one.
