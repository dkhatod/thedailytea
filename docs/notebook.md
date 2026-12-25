# Notebook

The signed-in reader's notes and the material they keep on `/notes`. A separate development-only study at `/studies/notebook` uses fictional data and is not this contract.

| Area | Contract | Source/owner |
|---|---|---|
| Notes | A note is identified by its UUID, never its title; wiki links resolve by id and render the current title. Notebook prefs live at `/v1/notebook/prefs`; a failed preference load never writes defaults over a stored row. | `backend/app/api/v1/notes.py`, `backend/app/api/v1/notebook_prefs.py` |
| Kept material | Kept rows belong to the note and pin the exact immutable item version. Removing an attached source hides only unkept browsing material. A shared comment can be set aside per note. | [data model](data-model.md#7-reading-and-notebook) |
| Search | Saved-reading search for notes accepts `query` up to 200 characters and 12 terms, `limit` 1 to 50 with cursor paging, and `seen_only` defaulting to true. Search terms stay out of URLs and appearance storage. Preview does not attach; explicit attachment uses the kept-material API. A non-success or malformed upstream response is a failure, never an empty result. | `backend/app/api/v1/item_search.py`, `backend/app/repositories/notes.py`, `backend/app/schemas/item_search.py` |
| Return to kept passage | A kept mark returns to its exact version, block and UTF-16 range on the paper route: the current frame's printed page when the frozen wire plan verifiably reconstructs the block, otherwise the exact article with an explicit unavailable-location notice. The printed `body:N` group and the mark's `block_index` name the same stored item-version payload block, even after page chrome is removed; a drop cap's carved `initial_text` and its lines reconstruct that block as printed. The session reading context carries path, item, version, block and range only, never quote or note content. | `frontend/src/lib/notes/readingContext.ts`, `frontend/src/lib/reader/printedPassage.ts`, `frontend/src/lib/reader/Reader.svelte` |
| Wire | [openapi.json](../openapi.json) owns note, kept-material, aside and search routes and fields. | `backend/app/api/v1/notes.py` |
