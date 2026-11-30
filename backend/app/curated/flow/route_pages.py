"""Route-owned pages beyond the body: one responsibility, appended by the book.

A route states `page_slot="closing"`; the page's words come from style labels and
its numbers from typed measures. The book owns where it stands, not what it says.
"""

from __future__ import annotations

from collections.abc import Mapping

from app.curated.contracts.common import Reason
from app.curated.contracts.facts import ItemFacts
from app.curated.contracts.form_route import RouteSelection
from app.curated.contracts.page_plan import Page, Primitive, TextLine
from app.curated.contracts.style import Frame, Style


def closing_pages(
    route: RouteSelection | None,
    facts: Mapping[str, ItemFacts],
    style: Style,
    frame: Frame,
    *,
    first: int,
) -> list[Page]:
    """Any route may own a closing page; the book appends it before the colophon."""
    if route is None or route.page_slot != "closing":
        return []
    width = frame.width_px
    title = style.labels.get("closing.head", route.route_id)
    lines = [TextLine(text=title, width_px=int(width * 0.8))]
    lines += [
        TextLine(text=f"{m.code}: {int(m.value)}", width_px=int(width * 0.6))
        for item in facts.values()
        for m in item.measures
    ]
    primitives = [
        Primitive(
            type="text",
            role=role,
            x_px=36,
            y_px=y,
            w_px=width - 72,
            h_px=h,
            cut=cut,
            lines=body,
        )
        for role, y, h, cut, body in (
            ("title", 48, 64, "fraunces-600-opsz96", lines[:1]),
            ("body", 132, max(1, 24 * (len(lines) - 1)), "newsreader-400-opsz16", lines[1:]),
        )
    ]
    return [
        Page(
            n=first,
            role="closing",
            section=route.desk_id,
            slack_px=0,
            stock=True,
            primitives=primitives,
            finding=Reason(
                kind="layout",
                code="route.closing",
                params={"route_id": route.route_id, "slot": route.page_slot},
            ),
        )
    ]
