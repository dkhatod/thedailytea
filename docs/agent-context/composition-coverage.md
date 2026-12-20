# Composition card: final coverage and More

Question it answers: What belongs in More after the body prints, and which count reconciles the desk lines?
Entry point: `backend/app/curated/flow/more_entries.py::collect_more` owns residual membership; `backend/app/curated/flow/furniture/more.py::more_pages` draws the page; `backend/app/curated/flow/desk_more_count.py::restated_details` reconciles final counts.
Consumes / produces: editorial plan and ledger, `backend/app/curated/flow/printed.py::PrintedIds`, cuts and style rows -> `MoreEntries` with reasons, the More pages, and restated desk detail lines.
Never owns: desk claims (`backend/app/curated/editor/desks.py::desk_for`), front caps or plan order, style words.
Targeted verification: `uv run pytest backend/tests/test_curated_more.py backend/tests/test_curated_more_cuts.py backend/tests/test_curated_desk_truth.py backend/tests/test_curated_page_end.py -q`
Verified ref: `cb464fdb0` (2026-12-20)
