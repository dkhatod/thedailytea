"""A pairing page that ends short must name its air with a printer's mark.

The token reflow moved "Also out today" onto a page of its own on the live legacy A4
paper (p47): two small items at the top and 773 px of unnamed field below. A section
may end short, but the reader must see that the air is a close, not a lost pour.
"""

from __future__ import annotations

from app.curated.dev.review import real_day_plans
from app.curated.flow import compose, cuts_for
from app.curated.flow.furniture.end import END_MARK
from app.curated.styles import load_style


def test_a_short_pairing_page_names_its_close() -> None:
    style = load_style()
    plans = {name: (plan, pool) for name, plan, pool in real_day_plans()}
    plan, pool = plans["live-2026-11-16"]
    facts = {item.item_id: item for item in pool}
    paper = compose(
        style=style,
        plan=plan,
        facts=facts,
        cuts=cuts_for(style),
        frame_id="a4",
    )
    body_line = style.types["body"].line_px
    short = [
        page
        for page in paper.pages
        if not page.section
        and any(
            str(primitive.group_id or "").startswith("pairing:")
            for primitive in page.primitives
        )
        and page.slack_px > 3 * body_line
    ]
    pairing_pages = [
        page
        for page in paper.pages
        if not page.section
        and any(
            str(primitive.group_id or "").startswith("pairing:")
            for primitive in page.primitives
        )
    ]
    assert pairing_pages, "the live day's pairing page is the case this law protects"
    assert any(
        any(primitive.alt == END_MARK for primitive in page.primitives)
        for page in pairing_pages
    ), "a short pairing page must name its close"
    for page in short:
        assert any(primitive.alt == END_MARK for primitive in page.primitives), (
            page.n,
            page.slack_px,
        )
