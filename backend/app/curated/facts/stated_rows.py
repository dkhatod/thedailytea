"""Reading the ordered rows a payload states: source order, title and optional duration.

The payload names its rows under `rows`, each a record with a stated `title` and an
optional duration in milliseconds (`ms`). A row without a readable title is absent, never
invented; a duration that states no positive whole second is absent, never zero.
"""

from __future__ import annotations

from collections.abc import Mapping

from app.curated.contracts.ordered_rows import OrderedRow

from .clean import prose
from .values import mapping, positive, text


def stated_rows(payload: Mapping[str, object]) -> tuple[OrderedRow, ...]:
    """Every row the payload states with a title, in its own order."""
    raw = payload.get("rows")
    if not isinstance(raw, list):
        return ()
    kept: list[OrderedRow] = []
    for entry in raw:
        row = mapping(entry)
        title = text(row.get("title"))
        if title is None:
            continue
        cleaned = prose(title)
        if not cleaned.strip():
            continue
        kept.append(OrderedRow(title=cleaned, duration_s=seconds(row.get("ms"))))
    return tuple(kept)


def seconds(value: object) -> int | None:
    """A positive millisecond duration as whole seconds, or `None` when none is stated."""
    milliseconds = positive(value)
    if milliseconds is None:
        return None
    whole = round(milliseconds / 1000)
    return whole if whole > 0 else None


__all__ = ["seconds", "stated_rows"]
