# Composition card: claim assignment and routing

Question it answers: Which desk may claim an item, and who owns hidden-section precedence?
Entry point: `backend/app/curated/editor/desks.py::desk_for`, over `backend/app/curated/editor/desks_open.py::open_desks`, called by `backend/app/curated/editor/desk_plan.py::make_desk_plan`.
Consumes / produces: `ItemFacts`, style claim rows and reader desk choices -> one desk id and one structured reason per item, then the editorial desk membership.
Never owns: More residual membership (`backend/app/curated/flow/more_entries.py::collect_more`), final printed counts (`backend/app/curated/flow/desk_more_count.py::restated_details`), or any narrative sentence.
Targeted verification: `uv run pytest backend/tests/test_curated_desk_rules.py backend/tests/test_curated_editor.py backend/tests/test_curated_editors_read.py -q`
Verified ref: `cb464fdb0` (2026-12-20)
