"""How many rows the index line needs, from the entries it prints (TASK-DK0351).

A fixed grid span cannot grow. The composer charged `INSIDE_ROWS = 1` for the line under the
nameplate while A1 printed **nine** section names, so the entries landed on the section band and
the lead's headline: 116px of text in an 18.8px row (2026-11-11 review).

So the rows are a **computation**: a row holds `INSIDE_ENTRIES_PER_ROW` entries, the line may take
`INSIDE_ROWS_MAX` rows, and the plan states the result — `index.rows`, with `showing` and `more`
when the cap truncates. The sheet reads that number and draws inside it. This module owns the rule;
`page_bounds` owns the furniture vocabulary it is counted in, and the sheet owns neither.
"""

from __future__ import annotations

#: Entries one row of the line can set. Short of a measurement, and deliberately generous: a row the
#: line does not use is a row the page did not spend, but a row it needs and does not own is two
#: texts in one place.
INSIDE_ENTRIES_PER_ROW = 3
#: The most rows the line may take. Past this the plan states what it shows (`showing`) and drops
#: (`more`): a cap is honest only where the truncation is named.
INSIDE_ROWS_MAX = 3


def inside_line_rows(entries: int) -> int:
    """The rows an index line of `entries` needs, capped, or 0 when there is nothing to name.

    One section is not a map: the line is skipped and the paper does not pay a row for it
    (ADR-0047).
    """
    if entries <= 1:
        return 0
    return min(INSIDE_ROWS_MAX, -(-entries // INSIDE_ENTRIES_PER_ROW))
