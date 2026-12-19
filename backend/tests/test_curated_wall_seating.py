"""A page form must return every story its marks actually print."""

from types import SimpleNamespace
from typing import cast

from app.curated.contracts.body_cut import HOUSE_RULE
from app.curated.editor.edition_plan import make_plan
from app.curated.flow import desk_pages
from app.curated.flow.book import cuts_for
from app.curated.flow.section_types import Built, Section
from tests.curated_editor_fixtures import edition
from tests.wall_fixtures import FORM_DESK, videos, walled_style


def test_wall_returns_the_stories_it_really_prints(monkeypatch):
    style = walled_style(FORM_DESK)
    items = videos(9)
    plan = make_plan(
        edition(*items, source_desks={"src1": "clips"}), cut_rule=HOUSE_RULE, style=style
    )
    desk = next(one for one in plan.desks if one.desk_id == "clips")
    frame = next(one for one in style.frames if one.frame_id == "a4")
    state = SimpleNamespace(
        style=style,
        facts={x.item_id: x for x in items},
        cuts=cuts_for(style),
        frame_width=frame.content_px,
        sections=[],
    )
    monkeypatch.setattr(desk_pages, "_character", lambda *_: {})
    monkeypatch.setattr(
        desk_pages,
        "make_section",
        lambda _state, **kw: Section(
            name=kw["name"], section_id=kw["name"], items=tuple(kw["items"])
        ),
    )
    record = style.desk_row("clips")
    assert record is not None
    spec = record.wall
    seated = desk_pages.wall_section(cast(Built, state), desk, list(desk.item_ids), spec)
    printed = {
        part.item_id
        for item in state.sections[0].items
        for part in item.parts
        if part.type == "picture" and part.item_id
    }
    assert printed
    assert set(seated) == printed
