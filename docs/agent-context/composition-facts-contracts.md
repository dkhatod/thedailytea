# Composition card: facts and contracts

Question it answers: What may one stored item print, and which shapes may every stage share?
Entry point: `backend/app/curated/facts/build.py::build_facts`; shared shapes in `backend/app/curated/contracts/common.py::Reason` and `backend/app/curated/errors.py::Refusal`.
Consumes / produces: one stored version and a per-source adapter (`backend/app/curated/facts/adapters/__init__.py::ADAPTERS`) -> `ItemFacts` and the shared contract types.
Never owns: desk claims or ranking (`backend/app/curated/editor/desks.py::desk_for`), page geometry, style values.
Targeted verification: `uv run lint-imports`; `uv run pytest backend/tests/test_curated_facts.py backend/tests/test_curated_facts_generic.py backend/tests/test_curated_breaks.py -q`
Verified ref: `cb464fdb0` (2026-12-20)
