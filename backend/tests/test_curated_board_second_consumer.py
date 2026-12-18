"""A second desk can draw the item board by adding style rows, not engine code."""

from copy import deepcopy

from app.curated.contracts.body_cut import HOUSE_RULE
from app.curated.contracts.editorial import Preset
from app.curated.contracts.style import Style
from app.curated.editor.edition_plan import make_plan
from app.curated.styles import style_document
from app.services.curated_compose import compose_plans
from tests.curated_editor_fixtures import edition, facts, with_a_stated_break


def test_another_desk_and_shape_use_the_board_from_style_rows() -> None:
    document = style_document()
    original = next(row for row in document["form_routes"] if row["route_id"] == "procedure.board")
    route = deepcopy(original)
    route.update(
        {"route_id": "story.board", "shape": "story", "desk_id": "news", "drawer": "story.board"}
    )
    route["predicates"] = [{"path": "facts.shape", "op": "eq", "value": "story"}]
    document["form_routes"].insert(0, route)
    recipe = deepcopy(document["form_recipes"]["procedure.board"])
    recipe["recipe_id"] = "story.board"
    recipe["requires"] = [{"path": "facts.shape", "op": "eq", "value": "story"}]
    document["form_recipes"]["story.board"] = recipe
    style = Style.model_validate(document)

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
    pictures = [
        part.item_id for page in pages for part in page.primitives if part.type == "picture"
    ]
    assert set(pictures) >= {"s0", "s1"}
