"""The room's identity and headline contracts: printed ids and complete words."""

from __future__ import annotations

from app.curated.contracts.shapes import Coverage
from app.curated.flow.printed import PrintedIds
from app.curated.styles import load_style
from tests.curated_editor_fixtures import HOUSE_RULE, edition, facts
from tests.test_curated_room import OUTLETS, _room_pages, _story


def test_room_items_count_as_printed_and_never_drop_a_headline_word() -> None:
    """A room page's headline prints every word and its item is in the printed-id authority."""

    style = load_style()
    long_title = (
        "SpaceX Intensifies Lunar Communications Strategy with Plan to Launch 605 "
        "Satellites for Lunarlink Network"
    )
    one = facts("w00", title=long_title, source="wire", minutes=None, words=12).model_copy(
        update={
            "topics": ("world",),
            "brief": "A single plain sentence.",
            "coverage": Coverage(outlets=OUTLETS[:8], position=1),
        }
    )
    others = [_story(n, b) for n, b in enumerate([5, 3, 2, 1], start=1)]
    lead = facts("lead", minutes=8, words=1600, source="src1", title="The pier reopens")
    from app.curated.editor.edition_plan import make_plan
    from app.services.curated_compose import compose_plans

    draft = edition(lead, one, *others, source_desks={"src1": "news", "wire": "world"})
    editorial = make_plan(draft, cut_rule=HOUSE_RULE, style=style)
    pool = {x.item_id: x for x in (lead, one, *others)}
    paper = compose_plans(style=style, editorial=editorial, facts=pool).lead_frame
    page = _room_pages(paper)[0]
    printed = PrintedIds.of_pages([page]).ids
    room_items = {
        p.item_id for p in page.primitives if p.item_id and (p.group_id or "").startswith("room:")
    }
    assert room_items and room_items <= printed, (room_items, printed)
    headline = next(p for p in page.primitives if p.role == "title" and p.item_id == "w00")
    assert "Network" in " ".join(line.text for line in headline.lines)
