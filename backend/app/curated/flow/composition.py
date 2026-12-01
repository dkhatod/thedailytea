"""Compose a named block composition into the pages the reader draws.

The department's geometry lives in style data: `blocks.json` names the layers and
effects, `tokens.json` states the floors, and `forms.json` names which block draws
the lead, a follower and a wall. This module is the one interpreter: it resolves
typed facts and writes existing plan fields. Fact words, measured text, layer
placement, wall sheets and accessibility checks each own one small module.
"""

from __future__ import annotations

from collections.abc import Mapping, Sequence

from app.curated.contracts.common import Reason
from app.curated.contracts.editorial import EditorialPlan
from app.curated.contracts.facts import Entry, ItemFacts
from app.curated.contracts.form_grammar import FormDirection
from app.curated.contracts.form_recipe import FormRecipe
from app.curated.contracts.form_route import RouteSelection
from app.curated.contracts.page_plan import Page, PagePlan, Primitive, PrimitiveRef
from app.curated.contracts.style import Frame, Style

from .composition_checks import check_accessible_layer, with_furniture
from .composition_facts import entries_for, token_for, values_for
from .composition_lead import (
    band_field,
    band_lockup,
    lead_lockup,
    numeral,
    poster,
    sky_field,
)
from .composition_text import furniture_text
from .composition_types import Scene, Slots, scene_for
from .composition_wall import wall_cover, wall_field, wall_sheet
from .errors import FlowError
from .form_compose import selected_recipe
from .form_marks import compile_form_marks, validate_form_marks
from .form_method import arrange
from .form_primitives import _floors, _groups, _text, band_height
from .plan import palette_for_look
from .shape_layout import ShapeResult


def compose_named(name: str, scene: Scene) -> list[Primitive]:
    """A named block's page: a `regions` shape is solved, a layer tree is drawn."""
    block = scene.style.blocks.get(name)
    if block is None:
        raise FlowError(f"the style has no composition `{name}`")
    if block.primitives[0].type == "regions":
        from .shape_layout import render_shape

        def values_for(index: int) -> Slots:
            rows = scene.rows[min(index, len(scene.rows) - 1) :][:1] or scene.rows[:1]
            return values_for_rows(rows, scene)

        from .book import cuts_for

        return render_shape(scene, block, cuts_for(scene.style), values_for).primitives
    out: list[Primitive] = []
    for primitive in block.primitives:
        if primitive.type == "stack":
            for child in primitive.children:
                out.extend(part_of(child, scene))
        else:
            out.extend(part_of(primitive, scene))
    return out


def composed_shape(
    editorial: EditorialPlan,
    facts: Mapping[str, ItemFacts],
    style: Style,
    frame_id: str,
    *,
    drawer: str | None = None,
) -> tuple[str, ShapeResult]:
    """The page shape a route draws on this frame, with its solved rows."""
    from .book import cuts_for
    from .shape_layout import render_shape

    admitted = admitted_composition(editorial, facts, style, frame_id, drawer=drawer)
    if admitted is None:
        raise FlowError("no composed route on this frame")
    route, direction, recipe, frame = admitted
    name = route.composition or recipe.composition
    if name is None:
        raise FlowError("the route names no composition")
    block = style.blocks[name]
    if block.primitives[0].type != "regions":
        raise FlowError(f"`{name}` is not a page shape")
    groups = _groups(route, entries_for(editorial, facts, route))
    floors = _floors(direction, route)
    choice = arrange(groups, frame, floors)
    rows = [row for _, band_rows in groups[: choice.lead_bands] for row in band_rows] or groups[0][
        1
    ]
    scene = scene_for(
        style, direction, route, frame, rows, groups[0][0], floors, len(groups), frame.height_px
    )

    def values_for_entry(index: int) -> Slots:
        one = rows[min(index, len(rows) - 1) :][:1] or rows[:1]
        return values_for(one, style, direction, route, len(groups))

    result: ShapeResult = render_shape(scene, block, cuts_for(style), values_for_entry)
    return name, result


def values_for_rows(rows: Sequence[Entry], scene: Scene) -> Slots:
    """The words one row's entries print, from the same resolver every band uses."""
    return values_for(rows, scene.style, scene.direction, scene.route, len(scene.rows))


def part_of(primitive: object, scene: Scene) -> list[Primitive]:
    """One block primitive becomes its plan primitives, effects included."""
    from app.curated.contracts.block_language import Primitive as StylePrimitive

    if not isinstance(primitive, StylePrimitive):
        raise FlowError("a composition holds only typed primitives")
    if primitive.type == "layer":
        return layer_of(primitive, scene)
    if primitive.type == "text":
        return furniture_text(primitive, scene)
    if primitive.type == "picture":
        return wall_cover(primitive, scene)
    raise FlowError(f"a composition cannot draw a `{primitive.type}` outside a layer")


def layer_of(primitive: object, scene: Scene) -> list[Primitive]:
    """Place one mass on its picture, or on the paper when no region qualifies."""
    from app.curated.contracts.block_language import Primitive as StylePrimitive

    if not isinstance(primitive, StylePrimitive):
        raise FlowError("a composition holds only typed primitives")
    kind = primitive.style or ""
    if kind == "sky.field":
        return sky_field(primitive, scene)
    if kind == "poster.plate":
        return poster(primitive, scene)
    if kind == "lead.lockup":
        return lead_lockup(primitive, scene)
    if kind == "numeral.cut":
        return numeral(primitive, scene)
    if kind == "band.field":
        return band_field(primitive, scene)
    if kind == "band.lockup":
        return band_lockup(primitive, scene)
    if kind == "wall.field":
        return wall_field(primitive, scene)
    raise FlowError(f"the composer has no placement for layer style `{kind}`")


def admitted_composition(
    editorial: EditorialPlan,
    facts: Mapping[str, ItemFacts],
    style: Style,
    frame_id: str,
    *,
    drawer: str | None = None,
) -> tuple[RouteSelection, FormDirection, FormRecipe, Frame] | None:
    """The one admission rule: a named composition, a frame and real entries."""
    chosen = selected_recipe(editorial, style, facts, drawer=drawer)
    if chosen is None:
        return None
    route, direction, recipe = chosen
    if recipe.composition is None:
        return None
    frame = next((one for one in style.frames if one.frame_id == frame_id), None)
    if frame is None or not entries_for(editorial, facts, route):
        return None
    return route, direction, recipe, frame


def will_render_composition(
    editorial: EditorialPlan,
    facts: Mapping[str, ItemFacts],
    style: Style,
    frame_id: str,
    *,
    drawer: str | None = None,
) -> bool:
    """Whether a block composition, not a hand-drawn drawer, owns this route."""
    return admitted_composition(editorial, facts, style, frame_id, drawer=drawer) is not None


def render_composition(
    plan: PagePlan,
    editorial: EditorialPlan,
    facts: Mapping[str, ItemFacts],
    style: Style,
    *,
    drawer: str | None = None,
) -> PagePlan:
    """Draw the selected department from its named blocks, once, before the reader."""
    admitted = admitted_composition(editorial, facts, style, plan.frame_id, drawer=drawer)
    if admitted is None:
        return plan
    route, direction, recipe, frame = admitted
    entries = entries_for(editorial, facts, route)
    groups = _groups(route, entries)
    floors = _floors(direction, route)
    choice = arrange(groups, frame, floors)
    narrow = frame.width_px < 500
    token = token_for(style, route)
    if token.lead_height_share is None:
        raise FlowError(f"{route.plane_token} states no lead height share")
    room = (
        frame.height_px
        - frame.folio_bottom_px
        - max(floors["folio_room_px"], floors.get("credit_room_px", floors["folio_room_px"]))
    )
    wanted = floors.get("phone_banner", floors.get("band", 0))
    if not narrow:
        wanted = floors.get("banner", wanted)
    if len(groups) == 1:
        lead_h = room
    elif narrow:
        lead_h = room - floors.get("follower_phone", floors.get("band", 0))
    else:
        lead_h = min(int(room * token.lead_height_share), wanted)
    on_lead, rest = groups[: choice.lead_bands], groups[choice.lead_bands :]
    sheets: list[tuple[str, list[Primitive]]] = []
    if on_lead:
        follower_room = max(0, room - lead_h)
        count = max(1, len(on_lead) - 1)
        key, _rows = on_lead[0]
        first = compose_named(
            route.composition or recipe.composition or "",
            scene_for(
                style,
                direction,
                route,
                frame,
                [
                    row
                    for _, band_rows in (groups if not route.followers else on_lead)
                    for row in band_rows
                ],
                key,
                floors,
                len(groups),
                lead_h,
            ),
        )
        if not route.followers:
            rest = []
        for index, (franchise, band_rows) in enumerate(on_lead[1:] if route.followers else ()):
            follower_h = (
                min(follower_room // count, band_height(band_rows, floors, narrow=narrow))
                if follower_room
                else 0
            )
            first.extend(
                compose_named(
                    recipe.follow_composition or "",
                    scene_for(
                        style,
                        direction,
                        route,
                        frame,
                        band_rows,
                        franchise,
                        floors,
                        len(groups),
                        follower_h,
                        y=lead_h + index * follower_h,
                        slot="follower",
                        right=index % 2 == 1 and not narrow,
                        studio=True,
                    ),
                )
            )
        if rest:
            first.append(
                _text(
                    "label",
                    style.labels.get("label.also_aired", "Also aired"),
                    x=16 if narrow else 36,
                    y=frame.height_px - frame.folio_bottom_px - 62,
                    w=frame.width_px - 32 if narrow else 300,
                    h=12,
                    size=9,
                    cut="newsreader-400-opsz16",
                    caps=True,
                    tracking=1.5,
                    tone="accent",
                )
            )
        sheets.append(("lead", first))
    for start in range(0, len(rest), choice.wall_size):
        wall = rest[start : start + choice.wall_size]
        sheets.append(
            (
                "wall",
                wall_sheet(
                    style,
                    direction,
                    route,
                    frame,
                    wall,
                    floors,
                    len(groups),
                    recipe.wall_composition or "watch.wall",
                    layer_of,
                ),
            )
        )
    template = plan.pages[0]
    total = max(1, len(sheets))
    pages: list[Page] = []
    watch_look = style.look("watch")
    watch_palette = palette_for_look(style, watch_look) if watch_look else None
    # The accessibility check must read the ink the reader draws. Watching states
    # its own Look; the base plan's chalk belongs to the paper departments.
    painted_plan = (
        plan.model_copy(update={"palette": watch_palette})
        if watch_palette is not None and route.desk_id == "watching"
        else plan
    )
    for number, (_kind, primitives) in enumerate(sheets or [("lead", [])], start=1):
        primitives = with_furniture(primitives, style, route, frame, number, total, entries, floors)
        findings: list[Reason] = []
        refused = check_accessible_layer(
            primitives, style, direction, painted_plan, findings, entries
        )
        if refused:
            primitives = [one for index, one in enumerate(primitives) if index not in refused]
        pages.append(
            Page(
                n=number,
                role="body",
                section="watch" if route.desk_id == "watching" else template.section,
                stock=route.desk_id == "watching" or template.stock,
                palette=watch_palette if route.desk_id == "watching" else None,
                slack_px=template.slack_px,
                primitives=primitives,
                air=number == 1,
                finding=(
                    choice.reason
                    if number == 1
                    else (findings[0] if findings else template.finding)
                ),
            )
        )
    marked = []
    for page in pages:
        primitives = compile_form_marks(
            direction, page.primitives, facts, ground=plan.palette.paper
        )
        validate_form_marks(primitives)
        marked.append(page.model_copy(update={"primitives": primitives}))
    return plan.model_copy(
        update={
            "pages": marked,
            "reading_order": [
                PrimitiveRef(page_n=page.n, index=index)
                for page in marked
                for index in range(len(page.primitives))
            ],
        }
    )
