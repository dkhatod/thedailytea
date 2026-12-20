"""The type column over a picture: the art's crop, its focal, and the ground the words take.

A page shape's row stands on art. This module owns the three answers that must agree:
which candidate the box prints (`pick`), where the crop's focal sits, and which column of
the art the words stand in (the scrim's solid core, clear of the subject). It is procedure
only; the candidates and the column's width are style data.
"""

from __future__ import annotations

from collections.abc import Callable

from app.curated.contracts.block_language import Primitive as StylePrimitive
from app.curated.contracts.common import Reason
from app.curated.contracts.facts import Entry, Picture

from ..block_parts import Slots
from ..composition_types import Scene
from ..pick_and_crop import Crop, pick


def entry_of(scene: Scene, index: int) -> Entry | None:
    """The entry a part prints: the row's stated index, else the composition's first."""
    return scene.rows[min(index, len(scene.rows) - 1)] if scene.rows else None


def primitives_under(child: StylePrimitive) -> list[StylePrimitive]:
    """Every primitive in one row's subtree, the row included (one walk, no modes)."""
    out = [child]
    for one in child.children:
        out.extend(primitives_under(one))
    return out


def pick_paths(child: StylePrimitive) -> tuple[str, ...]:
    """The picture candidates a row states anywhere in its subtree (`pick`)."""
    return next((one.pick for one in primitives_under(child) if one.pick), ())


def pick_for(
    scene: Scene,
    index: int,
    paths: tuple[str, ...],
    box: tuple[int, int, int, int],
    core: int,
    side: str,
    *,
    ground: bool = False,
) -> Crop | None:
    """The best candidate for one box, chosen from the entry the index prints.

    `ground` says the row stands a full-bleed picture under its words: the image's own width
    must hold the drawn bleed at the density, so a small cover is refused there (a detail
    plate's crop window is the test instead).
    """
    entry = entry_of(scene, index)
    if entry is None:
        return None
    usable = [(getattr(entry, path.rpartition(".")[2], None), path) for path in paths]
    usable = [(one, path) for one, path in usable if one is not None]
    if not usable:
        return None
    return pick(
        usable,
        box,
        min(1.0, core / max(1, box[2])),
        side,
        scene.route.route_id + entry.entry_id,
        scene.style.picture_density,
        tuple(scene.style.shot_rules.prefer),
        scene.style.shot_rules,
        ground=ground,
    )


def crop_findings(crop: Crop, w_px: int, h_px: int) -> list[Reason]:
    """The crop's own reasons: what it chose, and the honest plate when pixels run short."""
    out = [crop.reason]
    if crop.short is not None:
        out.append(crop.short)
    if crop.px_low and crop.hold is not None:
        out.append(
            Reason(
                kind="art",
                code="art.crop.px_low",
                params={
                    "source": crop.source,
                    "drawn": f"{w_px}x{h_px}",
                    "source_px": f"{crop.hold[0]}x{crop.hold[1]}",
                    "ratio": round(
                        max(w_px / max(1, crop.hold[0]), h_px / max(1, crop.hold[1])), 2
                    ),
                },
            )
        )
    return out


def held(child: StylePrimitive) -> StylePrimitive:
    """The child with every picture's `bleed` dropped: an honest plate keeps its own size."""
    if child.type == "picture":
        return child.model_copy(
            update={"effects": tuple(one for one in child.effects if one != "bleed")}
        )
    if child.children:
        return child.model_copy(update={"children": [held(one) for one in child.children]})
    return child


def scoped(
    scene: Scene,
    values_for: Callable[[int], Slots],
    index: int,
    source: str | None = None,
    box: tuple[int, int, int, int] | None = None,
    paths: tuple[str, ...] = (),
    core: int = 0,
    side: str = "left",
    findings: list[Reason] | None = None,
    ground: bool | None = None,
) -> tuple[Slots, Picture | None, tuple[float, float] | None]:
    """The words, the picture and its crop focal the i-th entry prints.

    A row that says `entry.banner` stands on the wide sky; one that says `entry.picture`
    stands on the cover. A row that states neither takes the cover, else the banner. A
    repeat cell passes its own box, so each cell picks the art that serves that box.
    """
    if scene.items:
        item = scene.items[min(index, len(scene.items) - 1)]
        return values_for(index), item.picture, None
    if not scene.rows:
        return values_for(index), None, None
    entry = scene.rows[min(index, len(scene.rows) - 1)]
    if source == "entry.banner":
        picture = entry.banner or entry.picture
    elif source == "entry.picture":
        picture = entry.picture or entry.banner
    else:
        picture = entry.picture or entry.banner
    focal: tuple[float, float] | None = None
    if paths and box is not None:
        # A row that states the banner stands a full-bleed sky, so its picture's own width must
        # span the bleed (a 460 px cover is refused there, L2.6). A caller that knows the row
        # says so itself; the stated source is the other, data-only answer.
        sky = ground if ground is not None else source == "entry.banner"
        crop = pick_for(scene, index, paths, box, core, side, ground=sky)
        if crop is not None:
            picture, focal = crop.picture, crop.focal
            if findings is not None:
                findings.extend(crop_findings(crop, box[2], box[3]))
    return values_for(index), picture, focal


def scope_for(
    scene: Scene,
    values_for: Callable[[int], Slots],
    source: str | None,
    paths: tuple[str, ...],
    core: int,
    side: str,
    findings: list[Reason] | None,
    ground: bool = False,
) -> Callable[[int, tuple[int, int, int, int] | None], tuple[Slots, Picture | None, tuple | None]]:
    """The i-th entry's scope for one child: a repeat cell passes its own box.

    `ground` is the row's own fact (its picture stands a full-bleed sky), so each cell's pick
    measures the drawn bleed against the file's width exactly as the row's own pick does.
    """

    def scope(
        index: int, box: tuple[int, int, int, int] | None
    ) -> tuple[Slots, Picture | None, tuple[float, float] | None]:
        return scoped(
            scene, values_for, index, source, box, paths, core, side, findings, ground=ground
        )

    return scope


def ground_box(
    box: tuple[int, int, int, int],
    child: StylePrimitive,
    picture: Picture | None,
    scene: Scene,
    picked_side: str | None = None,
) -> tuple[int, int, int, int]:
    """The box a layer's type stands in: one measured ground, never across a boundary.

    A ground picture is cropped to the layer's box, so the cells under the type are the
    picture's own. The art's quiet region is the first answer; where it does not reach the
    type's side, the layer's scrim column is the ground (the show's own chord, never a
    flat black). The picture keeps the layer's full box: its `bleed` claims the frame.
    """
    if picture is None:
        return box
    cell = child
    if child.type == "repeat":
        # One cell across the row: the cell's own layer states the column. A multi-cell
        # repeat is a koma, not a column, and keeps its box.
        if (child.cells or 1) != 1:
            return box
        cell = next((one for one in child.children if one.type == "layer"), child)
    if cell.type != "layer" or not cell.children:
        return box
    if not any(one.type != "picture" for one in cell.children):
        return box
    if not any(one.type == "picture" for one in cell.children):
        # A layer that prints no picture has no ground to measure: its words stand in the
        # layer's whole box. A layer that only *names* an entry's picture was narrowed to the
        # scrim column and lost its own measure there.
        return box
    x, y, w, h = box
    scrim = int(scene.direction.palette.scrim_px or 0)
    # The shape states the column its words stand in (the scrim's solid core); the
    # gradient's tail is past it, so the type never sits on the fade.
    core = next((one.scrim_core_px for one in cell.children if one.scrim_core_px), None)
    column = min(w, int(core or scrim))
    if column <= 0 or column >= w:
        return box
    side = picked_side or next((one.scrim_side for one in cell.children if one.scrim_side), None)
    if side == "bottom":
        return (x, y + h - column, w, column)
    if side == "right":
        return (x + w - column, y, column, h)
    return (x, y, column, h)


__all__ = [
    "crop_findings",
    "entry_of",
    "ground_box",
    "held",
    "pick_for",
    "pick_paths",
    "primitives_under",
    "scope_for",
    "scoped",
]
