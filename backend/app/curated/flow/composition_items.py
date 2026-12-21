"""Draw item-based desk compositions before the book makes navigation and More."""

from __future__ import annotations

from collections.abc import Mapping, Sequence

from app.curated.contracts.common import Reason
from app.curated.contracts.editorial import EditorialPlan
from app.curated.contracts.facts import ItemFacts
from app.curated.contracts.page_plan import Page
from app.curated.contracts.style import Frame, Style

from .composition import shape_named
from .composition_facts import items_for
from .composition_types import item_scene_for
from .form_compose import selected_recipe
from .plan_assemble import desk_of_group


def render_item_compositions(
    body: Sequence[Page],
    editorial: EditorialPlan,
    facts: Mapping[str, ItemFacts],
    style: Style,
    frame: Frame,
    *,
    drawer: str | None = None,
) -> tuple[list[Page], list[Reason]]:
    """Replace owned pages only after every owned item has a place.

    This runs before contents and More, so both consumers see the final page ownership and
    numbers. If the board cannot place every item, the existing desk stays intact.
    """
    pages = list(body)
    findings: list[Reason] = []
    routes = editorial.art.routes or ((editorial.art.route,) if editorial.art.route else ())
    incumbent = editorial.art.route.route_id if editorial.art.route else None
    for route in routes:
        if route.count_from != "facts":
            continue
        chosen = selected_recipe(
            editorial,
            style,
            facts,
            route=route,
            drawer=drawer if route.route_id == incumbent else None,
        )
        if chosen is None:
            continue
        route, direction, recipe = chosen
        name = route.composition or recipe.composition
        remaining = items_for(editorial, facts, route)
        owned = [page for page in pages if page.desk == route.desk_id]
        if name is None or not remaining or not owned:
            continue
        item_ids = {item.item_id for item in remaining}
        drawn: list[Page] = []
        attempts: list[Reason] = []
        while remaining:
            scene = item_scene_for(style, direction, route, frame, remaining)
            shape = shape_named(name, scene, findings=attempts)
            printed = {
                part.item_id for part in shape.primitives if part.type == "picture" and part.item_id
            }
            if shape.refused is not None:
                attempts.append(shape.refused)
                break
            if not printed:
                break
            feature_ids = {feature.item_id for feature in editorial.features}
            page_ids = [item.item_id for item in remaining if item.item_id in printed]
            template = owned[min(len(drawn), len(owned) - 1)]
            drawn.append(
                template.model_copy(
                    update={
                        "primitives": shape.primitives,
                        "feats": [item_id for item_id in page_ids if item_id in feature_ids],
                        "rids": [item_id for item_id in page_ids if item_id not in feature_ids],
                        "blocks": [],
                        "refs": {},
                        "shape": None,
                    }
                )
            )
            remaining = [item for item in remaining if item.item_id not in printed]
        findings.extend(attempts)
        if remaining:
            continue
        first = next(index for index, page in enumerate(pages) if page.desk == route.desk_id)
        before = _without_items(pages[:first], route.desk_id, item_ids)
        after = _without_items(pages[first:], route.desk_id, item_ids)
        pages = [*before, *drawn, *after]
        start = body[0].n if body else 1
        pages = [page.model_copy(update={"n": start + i}) for i, page in enumerate(pages)]
    return pages, findings


def _without_items(pages: Sequence[Page], desk_id: str, item_ids: set[str]) -> list[Page]:
    """Remove replaced material from shared pages, without removing another desk's ink."""
    kept: list[Page] = []
    for page in pages:
        if page.desk == desk_id:
            continue
        if page.desk:
            kept.append(page)
            continue
        parts = [
            part
            for part in page.primitives
            if part.item_id not in item_ids and desk_of_group(part.group_id or "") != desk_id
        ]
        if not parts and not (set(page.feats + page.rids) - item_ids):
            continue
        kept.append(
            page.model_copy(
                update={
                    "primitives": parts,
                    "feats": [item for item in page.feats if item not in item_ids],
                    "rids": [item for item in page.rids if item not in item_ids],
                    "blocks": [block for block in page.blocks if block.item_id not in item_ids],
                }
            )
        )
    return kept
