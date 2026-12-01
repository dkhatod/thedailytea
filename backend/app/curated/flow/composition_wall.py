"""Place whole covers and their quiet field on a gallery sheet."""

from __future__ import annotations

from collections.abc import Callable, Mapping, Sequence

from app.curated.contracts.block_language import Primitive as StylePrimitive
from app.curated.contracts.facts import Entry
from app.curated.contracts.form_grammar import FormDirection
from app.curated.contracts.form_route import RouteSelection
from app.curated.contracts.page_plan import Primitive
from app.curated.contracts.picture_facts import of
from app.curated.contracts.style import Frame, Style

from .composition_facts import floor_of, title_of, token_for
from .composition_text import emit, text_part
from .composition_types import Scene, scene_for
from .errors import FlowError
from .form_method import ground_of
from .form_primitives import _lines, _picture


def wall_field(primitive: object, scene: Scene) -> list[Primitive]:
    """The wall's quiet chord at the foot, taken from the first band's art."""

    if not isinstance(primitive, StylePrimitive):
        raise FlowError("a composition holds only typed primitives")
    narrow = scene.frame.width_px < 500
    foot_y = floor_of(scene.floors, "wall_field_y", narrow, 560 if narrow else 760)
    foot_h = max(
        scene.floors["wall_field_min_px"],
        scene.frame.height_px
        - scene.frame.folio_bottom_px
        - foot_y
        - scene.floors["wall_field_clear_px"],
    )
    entry = scene.rows[0]
    ground = ground_of(entry)
    if ground.picture is None:
        return []
    part = _picture(
        entry,
        ground.picture,
        x=0,
        y=foot_y,
        w=scene.frame.width_px,
        h=foot_h,
        role="ground",
        slot="follower",
        franchise="",
        group="wall:field",
        fit="cover",
        treatment="scrim",
    )
    return emit(primitive, scene, part, entry=entry)


def wall_sheet(
    style: Style,
    direction: FormDirection,
    route: RouteSelection,
    frame: Frame,
    groups: Sequence[tuple[str, Sequence[Entry]]],
    floors: Mapping[str, int],
    total: int,
    wall_name: str,
    place: Callable[[object, Scene], list[Primitive]],
    *,
    continued: bool = False,
) -> list[Primitive]:
    """A gallery sheet: fewer, larger covers, each keeping its own aspect."""
    block = style.blocks.get(wall_name)
    if block is None:
        raise FlowError(f"the style has no wall composition for {route.route_id}")
    # A wall labels each plate with the show's own series id; the band key may be
    # its canonical franchise, which can name the PARENT of a side-story.
    entries = [(rows[0].series_id or key, rows[0]) for key, rows in groups]
    scene = scene_for(
        style,
        direction,
        route,
        frame,
        [entry for _, entry in entries],
        "",
        floors,
        len(entries),
        0,
        slot="index",
    )
    primitives: list[Primitive] = []
    for primitive in block.primitives:
        if primitive.type == "layer" and primitive.style == "wall.field":
            primitives.extend(place(primitive, scene))
        elif primitive.type == "text" and primitive.style == "masthead":
            # A later page carries a thin running head, never the paper's masthead: the
            # masthead stands on the cover alone (docs §13).
            narrow = frame.width_px < 500
            primitives.extend(
                text_part(
                    scene,
                    role="masthead",
                    text=str(
                        style.labels.get(
                            "watch.running_head", "The Daily Tea · Watching · continued"
                        )
                    ),
                    x=floor_of(floors, "wall_mast_x", narrow, 16 if narrow else 38),
                    y=floor_of(floors, "wall_mast_y", narrow, 10 if narrow else 16),
                    w=floor_of(floors, "wall_mast_w", narrow, 260 if narrow else 480),
                    h=14,
                    size=10 if narrow else 11,
                    cut=token_for(scene.style, scene.route).cuts["text"],
                    tracking=1.1,
                    caps=True,
                    tone="chalk",
                )
            )
        elif primitive.type == "text" and primitive.style == "label":
            narrow = frame.width_px < 500
            primitives.extend(
                text_part(
                    scene,
                    role="label",
                    text=str(
                        style.labels.get("watch.desk.continued", "Watching · Anime · continued")
                        if continued
                        else scene.values["route.desk"]
                    ),
                    x=floor_of(
                        floors,
                        "wall_desk_x",
                        narrow,
                        196 if narrow else frame.width_px - floors["wall_desk_right_px"],
                    ),
                    y=floor_of(floors, "wall_desk_y", narrow, 13 if narrow else 22),
                    w=floor_of(floors, "wall_desk_w", narrow, 178 if narrow else 260),
                    h=14,
                    size=8 if narrow else 9,
                    cut=token_for(scene.style, scene.route).cuts["text"],
                    tracking=0.5 if narrow else 1.1,
                    caps=True,
                    align="right" if narrow else "left",
                    tone="paper",
                )
            )
    primitives.extend(wall_covers(style, direction, route, frame, entries, floors, wall_name))
    return primitives


def wall_covers(
    style: Style,
    direction: FormDirection,
    route: RouteSelection,
    frame: Frame,
    entries: Sequence[tuple[str, Entry]],
    floors: Mapping[str, int],
    wall_name: str,
) -> list[Primitive]:
    """Place whole covers in the rung's grid, with their own titles below."""
    block = style.blocks.get(wall_name)
    if block is None:
        raise FlowError("the wall block is missing")
    cover = next((one for one in block.primitives if one.style == "wall.cover"), None)
    narrow = frame.width_px < 500
    if cover is None:
        raise FlowError("the wall block names no cover layer")
    cells: list[tuple[int, int, int, int, int, int]] = []
    if narrow:
        gap, left = (
            floor_of(floors, "wall_gap", narrow, 8),
            floor_of(floors, "wall_left", narrow, 8),
        )
        cell_w = (frame.width_px - 2 * left - gap) // 2
        for index, _ in enumerate(entries):
            cells.append(
                (
                    index,
                    left + (index % 2) * (cell_w + gap),
                    floors["wall_phone_top"] + (index // 2) * floors["wall_phone_row"],
                    cell_w,
                    292,
                    10,
                )
            )
    elif len(entries) <= 2:
        cells.append(
            (
                0,
                floors["wall_cell_x0"],
                floors["wall_cell_y0"],
                floors["wall_cell_w0"],
                floors["wall_cell_h0"],
                floors["wall_cell_size0"],
            )
        )
        if len(entries) == 2:
            cells.append(
                (
                    1,
                    floors["wall_cell_x1"],
                    floors["wall_cell_y1"],
                    floors["wall_cell_w1"],
                    floors["wall_cell_h1_two"],
                    floors["wall_cell_size1"],
                )
            )
    elif len(entries) == 3:
        cells.append(
            (
                0,
                floors["wall_cell_x0"],
                floors["wall_cell_y0"],
                floors["wall_cell_w0"],
                floors["wall_cell_h0"],
                floors["wall_cell_size0"],
            )
        )
        cells.append((1, 496, 96, 278, 322, 11))
        cells.append((2, 496, 432, 278, 320, 11))
    else:
        gap, left = (
            floor_of(floors, "wall_gap", narrow, 8),
            floor_of(floors, "wall_left", narrow, 20),
        )
        cell_w = (frame.width_px - 2 * left - gap) // 2
        for index, _ in enumerate(entries):
            cells.append(
                (
                    index,
                    left + (index % 2) * (cell_w + gap),
                    96 + (index // 2) * 308,
                    cell_w,
                    300,
                    12,
                )
            )
    out: list[Primitive] = []
    for index, x, y, w, h, size in cells:
        if index >= len(entries):
            break
        key, entry = entries[index]
        picture = entry.picture
        capacity = of(picture).capacity if picture is not None else None
        native_w = capacity.px_w if capacity is not None else None
        native_h = capacity.px_h if capacity is not None else None
        label_h = size + 6
        if (
            picture is not None
            and picture.url
            and picture.facts.affordance.refusal != "missing_file"
        ):
            drawn_w = min(w, native_w or w)
            drawn_h = min(h, round(drawn_w * (native_h or h) / (native_w or drawn_w)))
            placed = _picture(
                entry,
                picture,
                x=x,
                y=y,
                w=drawn_w,
                h=drawn_h,
                role="picture",
                slot="index",
                franchise="",
                group=f"wall:{key}",
            )
            out.append(placed)
            label_y = y + drawn_h - label_h - floors["wall_label_pad_px"]
        else:
            label_y = y + h - label_h - floors["wall_label_pad_px"]
        out.extend(
            text_part(
                scene_for(
                    style,
                    direction,
                    route,
                    frame,
                    [entry],
                    key,
                    floors,
                    len(entries),
                    0,
                    slot="index",
                ),
                role="title",
                text=title_of(entry),
                x=x,
                y=max(y, label_y),
                w=w,
                h=label_h,
                size=size,
                cut=token_for(style, route).cuts["display"],
                franchise=entry.series_id or "",
                group=f"wall:{key}:label",
                slot="index",
                lines=_lines(
                    title_of(entry),
                    w,
                    size,
                    token_for(style, route).cuts["display"],
                    token_for(style, route).display_tracking_px or 0.0,
                    limit=2,
                ),
            )
        )
    return out


def wall_cover(primitive: object, scene: Scene) -> list[Primitive]:
    """A cover layer outside the wall's own sheet has one native picture."""

    if not isinstance(primitive, StylePrimitive):
        raise FlowError("a composition holds only typed primitives")
    entry = scene.rows[0]
    picture = entry.picture
    if picture is None or not picture.url:
        return []
    capacity = of(picture).capacity
    width = min(primitive.ideal_px or capacity.px_w or scene.frame.width_px, capacity.px_w or 10**6)
    height = round(width * (capacity.px_h or width) / (capacity.px_w or width))
    part = _picture(
        entry,
        picture,
        x=0,
        y=0,
        w=width,
        h=height,
        role="picture",
        slot="index",
        franchise="",
        group=f"wall:{scene.franchise}",
    )
    return emit(primitive, scene, part, entry=entry)
