"""A second desk can draw the item board by adding style rows, not engine code."""

from app.curated.contracts.body_cut import HOUSE_RULE
from app.curated.contracts.editorial import Preset
from app.curated.editor.edition_plan import make_plan
from app.services.curated_compose import compose_plans
from tests.board_fixtures import story_board_style
from tests.curated_editor_fixtures import edition, facts, with_a_stated_break


def test_another_desk_and_shape_use_the_board_from_style_rows() -> None:
    style = story_board_style()
    items = [
        with_a_stated_break(facts(f"s{n}", source=f"feed{n}", title=f"Story {n}", picture=True))
        for n in range(3)
    ]
    cut = edition(
        *items,
        source_desks={f"feed{n}": "news" for n in range(3)},
        preset=Preset(time="long", lean="read", articles="auto", medium="screen"),
    )
    editorial = make_plan(cut, cut_rule=HOUSE_RULE, style=style)
    assert any(route.route_id == "story.board" for route in editorial.art.routes)
    result = compose_plans(
        style=style,
        editorial=editorial,
        facts={item.item_id: item for item in items},
        frames=("a4",),
    )
    pages = [page for page in result.page_plans["a4"].pages if page.desk == "news"]
    parts = [part for page in pages for part in page.primitives]
    titles = {
        part.group_id: part
        for part in parts
        if (part.group_id or "").startswith("shelf:") and (part.group_id or "").endswith(":title")
    }
    assert set(titles) == {f"shelf:s{n}:title" for n in range(3)}
    for n, item in enumerate(items):
        title = titles[f"shelf:s{n}:title"]
        assert title.item_id == item.item_id
        assert title.lines[0].text == item.title
    assert sorted(part.item_id or "" for part in parts if part.type == "picture") == [
        "s0",
        "s1",
        "s2",
    ]
