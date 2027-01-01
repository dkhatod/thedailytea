"""Style rows a second desk adds to use the item board, including a text-only composition."""

from __future__ import annotations

from copy import deepcopy

from app.curated.contracts.style import Style
from app.curated.styles import style_document


def story_board_style(block: str | None = None) -> Style:
    """The house style with a News story route; `block` names a second composition."""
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
    if block is not None:
        route["form"] = block
        recipe["composition"] = block
        document["blocks"][block] = {
            "needs": ["title"],
            "primitives": [
                {
                    "type": "regions",
                    "box": "content",
                    "gap_px": 0,
                    "children": [
                        {
                            "type": "region",
                            "id": "prose",
                            "height": {"fill": 1},
                            "children": [
                                {
                                    "type": "text",
                                    "style": "koma.title",
                                    "text": "{item.title}",
                                    "group": "prose:{entry}:title",
                                    "tone": "ink",
                                }
                            ],
                        }
                    ],
                }
            ],
        }
    return Style.model_validate(document)
