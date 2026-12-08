"""Accessibility and furniture checks on a composed page."""

from __future__ import annotations

from collections.abc import Mapping, Sequence

from app.curated.contracts.facts import Entry
from app.curated.contracts.form_route import RouteSelection
from app.curated.contracts.page_plan import Primitive
from app.curated.contracts.style import Frame, Style

from .composition_facts import credit_words, floor_of, token_for
from .form_primitives import _lines, _text


def with_furniture(
    primitives: list[Primitive],
    style: Style,
    route: RouteSelection,
    frame: Frame,
    number: int,
    total: int,
    entries: Sequence[Entry],
    floors: Mapping[str, int],
) -> list[Primitive]:
    """Every sheet states its sources and its folio, measured from the frame."""
    narrow = frame.width_px < 500
    token = token_for(style, route)
    credit_size = floors["credit_size"]
    words = credit_words(route, entries, style)
    lines = _lines(
        words,
        frame.width_px - floor_of(floors, "page_measure_pad_px", narrow, 48),
        credit_size,
        token.cuts["text"],
        limit=2 if narrow else 1,
    )
    credit = _text(
        "credit",
        words,
        x=floor_of(floors, "page_side_px", narrow, 24),
        y=(
            frame.height_px
            - frame.folio_bottom_px
            - floors["credit_foot_gap_px"]
            - credit_size * len(lines)
        ),
        w=frame.width_px - floor_of(floors, "page_measure_pad_px", narrow, 48),
        h=credit_size * len(lines) + 2,
        size=credit_size,
        cut=token.cuts["text"],
        lines=lines,
    )
    label = style.labels.get(route.folio_label or "", "")
    folio_words = (
        label.format(n=number, total=total)
        if label
        else f"The Daily Tea                    Watching · Anime · {number} / {total}"
    )
    folio = _text(
        "folio",
        folio_words,
        x=floor_of(floors, "page_side_px", narrow, 24),
        y=frame.height_px - frame.folio_bottom_px - floors["folio_foot_px"],
        w=frame.width_px - floor_of(floors, "page_measure_pad_px", narrow, 48),
        h=12,
        size=floors["folio_size"],
        cut=token.cuts["text"],
        caps=True,
        tracking=floors["folio_tracking_px"],
    )
    return [*primitives, credit, folio]
