# Subsystem: curated — the editorial engine, staged by newsroom role

Last verified against: 9b69d8f89 (2026-12-17)
Relevant code: `backend/app/curated/` · `backend/app/curated/contracts/` · `backend/app/curated/flow/` · `backend/app/curated/critic/`

## Key contract/invariants
- Directory name is role: contracts shape, facts read one item, editor chooses the edition, typeset measures text, flow pours pages, critic reports defects; `backend/app/curated/styles/magazine/` is designer data.
- The engine is deterministic: same facts + plan + style -> same page plan bytes. Specified by `docs/adr/0088-the-curated-engine.md` and `docs/composition-engine.md`.
- A failure is `backend/app/curated/errors.py::Refusal`; a reason is `backend/app/curated/contracts/common.py::Reason` (`AGENTS.md`'s contract).
- `pyproject.toml` `[tool.importlinter]` owns this directory's boundaries; `harness/harness.toml` owns the gated doc trigger.

## Call/data flow
- `backend/app/services/curated_compose.py` owns the path: pool -> `facts.build_facts` -> `editor.edit` -> `flow.book.compose` -> `critic.critique` -> `edition_writer`; `backend/app/curated/probes/` holds review fixtures.

## Tests and commands
- `uv run lint-imports`
- `uv run pytest backend/tests/test_curated_book.py backend/tests/test_curated_compose_plans.py -q`

## Known risks or uncertainty
- `backend/app/curated/flow/` is the largest stage; splitting waits for the land queue. A Python constant where a style row belongs is a gap (`docs/composition-engine-gaps.md`).
