# Composition card: style rows and negotiation

Question it answers: Which layout or procedure fits this material, and why did the alternatives refuse?
Entry point: `backend/app/curated/flow/settle/arrange.py::walked`, candidate judge `backend/app/curated/flow/candidate_walk.py::rank`, composition chooser `backend/app/curated/flow/desk_compositions.py::chosen_compositions`, recipe drawing `backend/app/curated/flow/form_compose.py::RecipePass`.
Consumes / produces: facts, editorial plan, style rows under `backend/app/curated/styles/`, and an external judge -> composed candidates, page plans and structured reasons.
Never owns: material facts, designer values (style rows own them), desk claims, or critic judgements.
Targeted verification: `uv run pytest backend/tests/test_curated_one_judge.py backend/tests/test_curated_compose_plans.py backend/tests/test_curated_desk_forms.py backend/tests/test_curated_form_capabilities.py -q`; `uv run lint-imports`
Verified ref: `cb464fdb0` (2026-12-20)
