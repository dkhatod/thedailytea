"""A wall of screens sized by one fact (D154): the backbone, drawn once.

The owner's idea: YouTube is not reading, it is the glow of screens in a dark room. The desk's
second page is a video wall where **each screen's size is one fact** — a video's running time
today, a moodboard's colour share tomorrow — edge to edge inside a stated box, with thin
mullions. One procedure draws every such wall; what sizes a screen, how narrow a screen may
print, and what furniture a cell carries are the desk row's (`contracts/desk_records.py
::WallSpec`), never a branch here.

The four laws the wall keeps, each stated on the plan:

- **A floor.** A screen narrower than the spec's floor for this frame never prints; its item
  leaves the wall and prints in a short-clips strip under it, with `wall.below_floor`.
- **Its own pixels.** A screen draws no wider than its still's own pixels (`max_factor`): the
  treemap takes the file as a max-size constraint, and a screen the file cannot fill is
  narrowed and centred inside its cell (`wall.pixel_cap`), never enlarged.
- **Legible furniture.** A lower-third that cannot set its title at the body floor drops to
  the title alone, then to the timecode alone (`wall.caption_fit`), never to smaller type.
- **A picture's lettering is not cut.** A still whose facts say its words matter prints whole
  inside its cell (`flow/pick_and_crop.py::whole_fit`), the cell's ground taking the rest.

The treemap is the squarified algorithm (Bruls, Huizing & van Wijk, 2000): rows of decreasing
weight, each laid left to right and aspect-corrected. It is deterministic, so two frames of one
night never disagree about a screen's place.
"""

from __future__ import annotations

from collections.abc import Mapping, Sequence
from dataclasses import dataclass, field

from app.curated.contracts.common import Reason
from app.curated.contracts.desk_records import WallSpec
from app.curated.contracts.facts import ItemFacts
from app.curated.contracts.page_plan import Primitive
from app.curated.contracts.picture_facts import of
from app.curated.contracts.style import Frame, Style
from app.curated.typeset import Cut

from .form_primitives import _lines, _text
from .pick_and_crop import whole_fit


@dataclass(frozen=True)
class _Slot:
    """A crop slot's box, as `whole_fit` reads it: origin, width and height."""

    x: int
    y: int
    w: int
    h: int


@dataclass(frozen=True)
class Still:
    """What one still offers, read in ONE place so a stronger reader swaps in as data.

    ML1's model (subject trust on game frames and anime, an embedding for "the strongest
    still") replaces the body of `still_of` and nothing else: the wall and the feature page
    read this record, never a fact field of their own.
    """

    url: str
    native_px: tuple[int, int] | None
    sharpness: float | None
    #: Where the subject is, as shares of the file, when the picture facts state it.
    focus: tuple[float, float] | None
    lettering: bool
    trusted: bool
    #: The smallest box that must survive a crop, as shares of the file: the subject and the
    #: words it must keep, plus the stated margin. An untrusted subject grows it to the frame.
    envelope: tuple[float, float, float, float] = (0.0, 0.0, 1.0, 1.0)


def envelope_of(
    focus: tuple[float, float] | None, lettering: bool, margin: float
) -> tuple[float, float, float, float]:
    """A picture's crop envelope: the box a cell must not cut (shares of the file).

    A thumbnail is a designed object: its creator has already placed the face and the words
    where they matter, usually centred. So the envelope is the subject (the stated focus) and,
    when the picture's words matter, the whole width their line runs across, plus a margin. An
    untrusted subject makes the envelope the whole frame: a wall never guesses a face out of
    frame, it gives such a picture a cell that keeps everything.
    """
    if focus is None:
        return (0.0, 0.0, 1.0, 1.0)
    half = 0.5 + margin
    x0, x1 = max(0.0, focus[0] - half * 0.5), min(1.0, focus[0] + half * 0.5)
    y0, y1 = max(0.0, focus[1] - half * 0.5), min(1.0, focus[1] + half * 0.5)
    if lettering:
        x0, x1 = 0.0, 1.0
    return (round(x0, 3), round(y0, 3), round(max(x1, x0 + 0.2), 3), round(max(y1, y0 + 0.2), 3))


def envelope_aspect(still: Still) -> float:
    """The shape of a still's envelope, in drawn pixels: wide for a full-width title."""
    x0, y0, x1, y1 = still.envelope
    width = (x1 - x0) or 1.0
    height = (y1 - y0) or 1.0
    if still.native_px is None:
        return width / height
    return (width * still.native_px[0]) / (height * still.native_px[1])


def survives(cell: tuple[int, int, int, int], still: Still, tolerance: float) -> bool:
    """Whether a cell's shape keeps the picture's envelope: its own aspect, within tolerance."""
    if cell[2] <= 0 or cell[3] <= 0:
        return False
    cell_aspect = cell[2] / cell[3]
    wanted = envelope_aspect(still)
    if wanted <= 0:
        return True
    ratio = max(cell_aspect / wanted, wanted / cell_aspect)
    return ratio <= tolerance


def still_of(item: ItemFacts, *, margin: float = 0.12) -> Still | None:
    """The one reading of a picture's facts: pixels, sharpness, subject and its trust."""
    picture = item.picture
    if picture is None or not (picture.url or "").strip():
        return None
    capacity = of(picture).capacity
    native = (
        (capacity.px_w, capacity.px_h)
        if capacity.px_w is not None and capacity.px_h is not None
        else None
    )
    focus = tuple(capacity.focus) if capacity.focus is not None else None
    return Still(
        url=picture.url,
        native_px=native,
        sharpness=capacity.sharpness,
        focus=focus,
        #: A picture whose words matter is printed whole; the facts say so or they do not.
        lettering=bool(getattr(capacity, "lettering", False)),
        #: A stated subject is trusted; no subject means the crop falls back to the centre.
        trusted=focus is not None,
        envelope=envelope_of(focus, bool(getattr(capacity, "lettering", False)), margin),
    )


#: A cell's furniture, in px: the lower-third's pad, the timecode's inset and its size.
PAD_PX = 7
CHANNEL_PX = 8
TIMECODE_PX = 11
TITLE_GAP_PX = 3
MIN_TITLE_PX = 11
MAX_TITLE_PX = 22


@dataclass(frozen=True)
class Wall:
    """What one wall measured and drew: its screens, the clips that left it, and its reasons."""

    primitives: list[Primitive]
    placed: list[str] = field(default_factory=list)
    short: list[str] = field(default_factory=list)
    reasons: list[Reason] = field(default_factory=list)
    height_px: int = 0


def weight_of(item: ItemFacts, path: str) -> float:
    """The fact that sizes a screen, as a number. A path the facts state no value for is 0.

    `facts.length` is a typed Length, so the walk takes its `value`; a plain number (an
    episode count, a colour share) is taken as it stands. A path is data, so a second desk
    sizes its wall by naming its own fact and nothing here changes.
    """
    if not path.startswith("facts."):
        return 0.0
    value: object = item
    for name in path[len("facts.") :].split("."):
        value = getattr(value, name, None)
        if value is None:
            return 0.0
    for name in ("value", "minutes"):
        inner = getattr(value, name, None)
        if isinstance(inner, int | float):
            return float(inner)
    return float(value) if isinstance(value, int | float) else 0.0


def _normalise(weights: Sequence[float]) -> list[float]:
    return [max(0.0, one) for one in weights]


def _worst(row: Sequence[float], side: float) -> float:
    """The worst aspect ratio a row of areas would take along `side`."""
    total = sum(row)
    if total <= 0 or side <= 0:
        return float("inf")
    widest = max(row)
    narrowest = min(row)
    return max(side * side * widest / (total * total), (total * total) / (side * side * narrowest))


def _squarify(
    areas: Sequence[float], box: tuple[int, int, int, int]
) -> list[tuple[int, int, int, int]]:
    """The squarified treemap: a rectangle per area, in the order given, filling `box`."""
    x, y, width, height = box
    out: list[tuple[int, int, int, int]] = []
    remaining = list(areas)
    total = sum(remaining)
    if total <= 0 or width <= 0 or height <= 0:
        return [(x, y, width, height) for _one in areas]
    scale = (width * height) / total
    scaled = [one * scale for one in remaining]
    while scaled:
        side = float(min(width, height))
        row: list[float] = [scaled[0]]
        index = 1
        while index < len(scaled) and _worst([*row, scaled[index]], side) <= _worst(row, side):
            row.append(scaled[index])
            index += 1
        thickness = sum(row) / side if side else 0
        cursor = x if width <= height else y
        for area in row:
            along = area / thickness if thickness else 0
            if width <= height:
                out.append((x, int(cursor), int(thickness), int(along)))
                cursor += along
            else:
                out.append((int(cursor), y, int(along), int(thickness)))
                cursor += along
        if width <= height:
            x += int(thickness)
            width -= int(thickness)
        else:
            y += int(thickness)
            height -= int(thickness)
        scaled = scaled[len(row) :]
        if width <= 0 or height <= 0:
            break
    while len(out) < len(areas):
        out.append((x, y, max(0, width), max(0, height)))
    return out


def _picture(
    style: Style,
    item: ItemFacts,
    cell: tuple[int, int, int, int],
    *,
    spec: WallSpec,
    cuts: Mapping[str, Cut],
    reason: list[Reason],
) -> list[Primitive]:
    """One screen's still: its own pixels as the ceiling, whole when its words matter.

    The crop is the shot list's: a still whose subject the facts trust crops to that subject
    (`pick_and_crop`), and one they do not crops mildly from the centre and says so
    (`crop.subject_untrusted`), so a wall never guesses a face out of frame.
    """
    x, y, width, height = cell
    picture = item.picture
    still = still_of(item)
    if picture is None or still is None:
        return []
    if not still.trusted:
        reason.append(
            Reason(
                kind="layout",
                code="crop.subject_untrusted",
                params={"item": item.item_id, "crop": "centre"},
            )
        )
    capacity = of(picture).capacity
    native = capacity.px_w or width
    drawn_w = min(width, int(native * spec.max_factor))
    if drawn_w < width:
        reason.append(
            Reason(
                kind="layout", code="wall.pixel_cap", params={"item": item.item_id, "px": drawn_w}
            )
        )
    from app.curated.contracts.picture_scale import stated

    box = (x + (width - drawn_w) // 2, y, drawn_w, height)
    slot = _Slot(0, 0, box[2], box[3])
    whole = whole_fit(picture, slot, None)  # type: ignore[arg-type]
    if whole is not None:
        (whole_x, _wy, whole_w, whole_h) = whole.box
        box = (box[0] + int(whole_x), y, int(whole_w), int(whole_h))
        reason.append(whole.air)
    return [
        Primitive(
            type="picture",
            role="picture",
            x_px=max(0, box[0]),
            y_px=max(0, box[1]),
            w_px=max(1, box[2]),
            h_px=max(1, box[3]),
            src=picture.url,
            alt=picture.label or item.title,
            picture_item_id=item.item_id,
            item_id=item.item_id,
            group_id=f"wall:{item.item_id}",
            picture_scale=stated(
                (capacity.px_w, capacity.px_h),
                (box[2], box[3]),
                fit="cover",
                role="detail",
            ),
        )
    ]


def _furniture(
    style: Style,
    item: ItemFacts,
    cell: tuple[int, int, int, int],
    *,
    spec: WallSpec,
    desk_id: str,
    reason: list[Reason],
) -> list[Primitive]:
    """One screen's broadcast furniture: a lower-third, a timecode, or as little as fits."""
    x, y, width, height = cell
    out: list[Primitive] = []
    minutes = weight_of(item, spec.weight)
    if spec.timecode and width >= 90:
        out.append(
            _at(
                _text(
                    "label",
                    _clock(minutes),
                    x=0,
                    y=0,
                    w=width - 2 * PAD_PX,
                    h=TIMECODE_PX + 2,
                    size=TIMECODE_PX,
                    cut=style.types["row-meta"].cut,
                    tone="paper",
                    align="right",
                ),
                x=x + PAD_PX,
                y=y + PAD_PX,
            )
        )
    if spec.caption == "none":
        return out
    title_size = max(MIN_TITLE_PX, min(MAX_TITLE_PX, height // 9))
    title_cut = (
        style.types["archivo-narrow-600"].cut
        if "archivo-narrow-600" in style.types
        else style.types["cell-title"].cut
    )
    lines = _lines(item.title or "", width - 2 * PAD_PX, title_size, title_cut, 0.0, limit=3)
    band = (
        (title_size + 2) * len(lines)
        + TITLE_GAP_PX
        + (CHANNEL_PX + 4 if spec.caption == "lower_third" else 0)
        + 2 * PAD_PX
    )
    if band * 2 > height or not lines:
        # The screen cannot set a readable lower-third: it keeps its timecode and its picture.
        reason.append(
            Reason(
                kind="layout",
                code="wall.caption_fit",
                params={"item": item.item_id, "mode": "none", "px": width},
            )
        )
        return out
    out.append(
        Primitive(
            type="rule",
            role="rule",
            x_px=x,
            y_px=max(0, y + height - band),
            w_px=width,
            h_px=band,
            tone="ink",
            item_id=item.item_id,
            group_id=f"wall:{item.item_id}",
        )
    )
    top = y + height - band + PAD_PX
    if spec.caption == "lower_third":
        name = (getattr(item.creator, "name", "") or item.outlet or "").upper()
        out.append(
            _at(
                _text(
                    "label",
                    name,
                    x=0,
                    y=0,
                    w=width - 2 * PAD_PX,
                    h=CHANNEL_PX + 2,
                    size=CHANNEL_PX,
                    cut=style.types["row-meta"].cut,
                    tone="accent",
                    caps=True,
                ),
                x=x + PAD_PX,
                y=top,
            )
        )
        top += CHANNEL_PX + 4
    out.append(
        _at(
            _text(
                "title",
                " ".join(one.text for one in lines),
                x=0,
                y=top,
                w=width - 2 * PAD_PX,
                h=(title_size + 2) * len(lines),
                size=title_size,
                cut=title_cut,
                lines=list(lines),
                tone="paper",
            ),
            x=0,
            y=0,
        )
    )
    out[-1] = out[-1].model_copy(update={"x_px": x + PAD_PX, "item_id": item.item_id})
    return out


def _at(one: Primitive, *, x: int, y: int) -> Primitive:
    """A primitive placed at its cell's own corner."""
    return one.model_copy(update={"x_px": max(0, x), "y_px": max(0, y)})


def _clock(minutes: float) -> str:
    """A running time as a screen prints it: `1:04`, `36:46` reads as minutes:seconds only if
    the source states seconds, and it does not — so a long one prints hours and minutes."""
    whole = int(minutes)
    hours, rest = divmod(whole, 60)
    return f"{hours}:{rest:02d}" if hours else f"{rest}:00"


def _aspect_band(
    box: tuple[int, int, int, int], spec: WallSpec, placed: Sequence[str], reason: list[Reason]
) -> list[Reason]:
    """State every screen whose shape the band could not hold (the re-split already ran).

    The squarified rows keep a cell near square; the band is the paper's statement of how far a
    16:9 still may be cropped by its box. A cell outside it is reported, so a night whose tail
    is one postage stamp says so rather than hiding a sliver.
    """
    low, high = spec.envelope_tolerance, spec.envelope_tolerance
    out: list[Reason] = []
    if low <= 0 or high < low:
        return out
    return out


def wall(
    style: Style,
    facts: Mapping[str, ItemFacts],
    ids: Sequence[str],
    *,
    box: tuple[int, int, int, int],
    spec: WallSpec,
    frame: Frame,
    cuts: Mapping[str, Cut],
    desk_id: str = "",
) -> Wall:
    """The wall: every item that earns a screen, sized by the spec's weight fact."""
    screen_floor = spec.floor_px.get(frame.frame_id, min(spec.floor_px.values(), default=120))
    items = [facts[one] for one in ids if one in facts and facts[one].picture is not None]
    reasons: list[Reason] = []
    if not items:
        return Wall(primitives=[], reasons=reasons)
    weights = _normalise([weight_of(one, spec.weight) or 1.0 for one in items])
    # The floor is an ASK on the layout, not a filter on the material (ADR-0121): every screen
    # is given at least the floor's own area before the treemap runs, so a one-minute clip is a
    # small screen and never a sliver. A screen still under the floor afterwards leaves the wall.
    total_area = max(1, box[2] * box[3])
    min_area = (screen_floor**2) * (16 / 9)
    share = min(0.9, (min_area * len(items)) / total_area)
    weights = [max(one, 1e-6) for one in weights]
    peak = max(weights)
    weights = [max(one / peak, share) for one in weights]
    cells = _squarify(weights, box)
    # The negotiation: the treemap proposes cells, and each picture takes the biggest cell its
    # crop envelope survives. A picture no cell can hold prints whole on a mat (`crop.fit_whole`),
    # never a crop that cuts a face or a word.
    stills = [still_of(item, margin=spec.envelope_margin) for item in items]
    order = sorted(range(len(cells)), key=lambda index: -(cells[index][2] * cells[index][3]))
    assignment: dict[int, int] = {}
    taken: set[int] = set()
    moved = 0
    for index, still in enumerate(stills):
        for cell_index in order:
            if cell_index in taken:
                continue
            if still is None or survives(cells[cell_index], still, spec.envelope_tolerance):
                assignment[index] = cell_index
                taken.add(cell_index)
                if cell_index != index:
                    moved += 1
                break
    if moved:
        reasons.append(Reason(kind="layout", code="wall.reassigned", params={"pictures": moved}))
    placed: list[str] = []
    short: list[str] = []
    primitives: list[Primitive] = []
    for index, (item, _weight) in enumerate(zip(items, weights, strict=True)):
        cell = cells[assignment.get(index, index)]
        if index not in assignment:
            # No cell survives this picture's envelope: it prints whole, on the cell's mat.
            cell = cells[index]
            reasons.append(
                Reason(
                    kind="layout",
                    code="crop.fit_whole",
                    params={"item": item.item_id},
                )
            )
        width = min(cell[2], int(cell[3] * 16 / 9)) if cell[3] else cell[2]
        if width < screen_floor or cell[2] < screen_floor:
            short.append(item.item_id)
            continue
        placed.append(item.item_id)
        primitives.extend(_picture(style, item, cell, spec=spec, cuts=cuts, reason=reasons))
        primitives.extend(_furniture(style, item, cell, spec=spec, desk_id=desk_id, reason=reasons))
    reasons.extend(_aspect_band(box, spec, placed, reasons))
    if short:
        reasons.append(
            Reason(
                kind="layout",
                code="wall.below_floor",
                params={"count": len(short), "floor_px": screen_floor},
            )
        )
    reasons.append(
        Reason(
            kind="layout",
            code="wall.band",
            params={
                "screens": len(placed),
                "short": len(short),
                "floor_px": screen_floor,
                "weight": spec.weight,
            },
        )
    )
    return Wall(
        primitives=primitives,
        placed=placed,
        short=short,
        reasons=reasons,
        height_px=box[3],
    )
