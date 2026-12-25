# Composition card: pages, folios and pacing

Question it answers: How does material fill columns and pages, where does a read end, and what page name and number print?
Entry point: `backend/app/curated/flow/pages/column_pour.py::place`, `backend/app/curated/flow/edition_sections.py::build`, `backend/app/curated/flow/pages/page_end.py::fill_last_page`, `backend/app/curated/flow/pages/page_names.py::align_folios`, `backend/app/curated/flow/pages/page_air.py::unstated_air`.
Consumes / produces: sections, measured primitives, style and the printed body -> page primitives, end marks, folios and air findings.
Never owns: desk claims, More residual membership, or designer values.
Targeted verification: `uv run pytest backend/tests/test_curated_pour.py backend/tests/test_curated_page_end.py backend/tests/test_curated_page_air.py backend/tests/test_curated_folio_gap.py backend/tests/test_curated_spine_rules.py -q`
Verified ref: `93c81023d` (2026-12-25)
