> **Expired on 13 November 2026.** This document describes the previous composition
> direction, which the owner has retired. Do not use it to design or build. The
> current direction is `docs/curated-edition-design.md`. The full retired text is
> preserved in git history: `git show 45b6dccd:docs/page-contract.md`.

# The page contract

Kept only as a redirect because `backend/tests/test_page_contract.py` parses the
constants table below and asserts it against
`backend/app/composition/page_contract.py`. Change the table and the module
together; the type ladder line must stay.

<!-- contract:constants — parsed by backend/tests/test_page_contract.py -->

| Constant | Value |
|---|---|
| GRID_COLUMNS | 12 |
| PAGE_ROWS_MIN | 24 |
| GRID_GUTTER_PX | 12 |
| JUMP_ROWS | 1 |
| FOOT_ROWS | 2 |
| EDITION_PAGES_MAX | 100 |
| STRIP_ROWS | 4 |
| BRIEF_HEADLINE_LINES | 2 |
| BRIEF_BODY_LINES | 4 |
| BRIEF_SOURCE_ROWS | 1 |
| BRIEF_ROWS_MAX | 8 |
| POINTER_MAX_LINES | 2 |
| MIN_MEASURE_CHARS | 20 |
| MIN_TYPE_PX | 10 |
| TYPE_SIZES_PER_PAGE_MAX | 4 |
| TEXT_COLUMNS_MIN_SPAN | 7 |
| RULE_MIN_ASPECT | 6.0 |
| RULE_WIDTH_FRACTION | 0.25 |
| SMALL_MAX_PX | 300 |
| SMALL_MAX_ROWS | 12 |
| FIGURE_MAX_ROWS | 14 |
| NAMEPLATE_ROWS_MAX | 6 |
| FURNITURE_ROWS_MAX | 3 |
| MASTHEAD_ROWS | 6 |
| SECTION_BAND_ROWS | 2 |
| SHARED_LABEL_ROWS | 2 |
| PANEL_HEADER_ROWS | 2 |
| PANEL_FOOTER_ROWS | 1 |
| ENTRY_MAX_PER_PAGE | 24 |

The type ladder is `TYPE_LADDER = 38, 22, 17, 13, 10` px.
