"""A block's height: a share of the page, and how many rows that buys (ADR-0044).

A block's height is a share of the page, not a row count: rows move with the type
size and the margins, so a stored count would mean something else after a type
change. `auto` — or no height at all — means the measure decides, which is what
every block a person does not touch prints at (ADR-0076).
"""

from __future__ import annotations

#: The height a block takes when nothing asks for a share: the measure decides.
AUTOMATIC_HEIGHT = "auto"

#: Every height name a layout may hold.
HEIGHTS = frozenset({AUTOMATIC_HEIGHT, "quarter", "half", "page"})

_HEIGHT_SHARES = {"quarter": 0.25, "half": 0.5, "page": 1.0}


def height_rows(height: str | None, rows_per_page: int) -> int | None:
    """The rows a height share buys on a page, or `None` when it is `auto`.

    Rounded to the nearest row and never below one, so a quarter of a short page
    still prints something. The walk spends this in whole entries.
    """
    share = _HEIGHT_SHARES.get(height or "")
    if share is None:
        return None
    return max(1, round(rows_per_page * share))


__all__ = ["AUTOMATIC_HEIGHT", "HEIGHTS", "height_rows"]
