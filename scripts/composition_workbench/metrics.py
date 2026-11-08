"""A declared text metric, so a page model can paginate without a browser.

An experiment that invents its own page model cannot borrow the production
composer's pixel measurements. It declares a metric instead — characters per
line, rows per page, the row cost of each block kind — and the gallery measures
the rendered result in a browser afterwards. Where the two disagree, that is
reported as drift: an estimate is allowed to be approximate, and pretending
otherwise is what makes a prototype misleading.
"""

from __future__ import annotations

import math
from dataclasses import dataclass
from typing import Any


@dataclass(frozen=True, slots=True)
class Metrics:
    rows_per_page: int = 58
    """Usable body rows on one page, below the running head and above the folio."""

    chars_per_line: int = 52
    """Average characters that fit one line at this measure and size."""

    line_cost: float = 1.15
    """Rows one line of set text occupies, including its leading."""

    block_gap: float = 0.9
    """Rows of space after a paragraph, list, or quote."""

    heading_rows: float = 2.4
    """Rows a source heading takes, including the clearance above it."""

    image_rows: float = 9.0
    """Rows a body picture takes when it prints inside the measure."""

    list_line_cost: float = 1.15


def _lines(text: str, chars_per_line: int) -> int:
    cleaned = " ".join(text.split())
    if not cleaned:
        return 1
    return max(1, math.ceil(len(cleaned) / max(1, chars_per_line)))


def block_rows(block: dict[str, Any], metrics: Metrics) -> float:
    """Rows one body block is estimated to take at this measure."""
    kind = block.get("kind")
    if kind == "heading":
        return metrics.heading_rows
    if kind == "image":
        return metrics.image_rows
    if kind == "list":
        entries = block.get("items") or []
        lines = sum(_lines(str(entry), metrics.chars_per_line) for entry in entries)
        return lines * metrics.list_line_cost + metrics.block_gap
    text = str(block.get("text") or "")
    return _lines(text, metrics.chars_per_line) * metrics.line_cost + metrics.block_gap


def rows_for(blocks: tuple[dict[str, Any], ...], metrics: Metrics) -> list[float]:
    return [block_rows(block, metrics) for block in blocks]


def fit(rows: list[float], start: int, capacity: float) -> tuple[int, float]:
    """How many whole blocks fit from `start`, and the rows they use.

    A block is never cut in half: the same rule the production composer follows
    (`backend/app/composition/split.py`). A block taller than a whole page is an
    unplaceable story, and the caller records that rather than clipping it.
    """
    taken = 0
    used = 0.0
    for index in range(start, len(rows)):
        if used + rows[index] > capacity:
            break
        used += rows[index]
        taken += 1
    return taken, used
