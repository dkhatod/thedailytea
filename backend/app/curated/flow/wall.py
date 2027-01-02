"""A wall of screens sized by one fact (D154): the backbone, drawn once.

The owner's idea: YouTube is not reading, it is the glow of screens in a dark room. The desk's
second page is a video wall where **each screen's size is one fact** — a video's running time
today, a moodboard's colour share tomorrow — edge to edge inside a stated box, with thin
mullions. One procedure draws every such wall; what sizes a screen, how narrow a screen may
print, and what furniture a cell carries are the desk row's (`contracts/wall_spec.py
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
from app.curated.contracts.facts import ItemFacts
from app.curated.contracts.page_plan import Primitive, TextLine
from app.curated.contracts.picture_facts import content_size, of
from app.curated.contracts.picture_provenance import source_digest
from app.curated.contracts.picture_scale import stated, with_enlargement
from app.curated.contracts.style import Frame, Style
from app.curated.contracts.wall_spec import WallSpec

from .contact_sheet import _board
from .film_words import weight_word
from .form_primitives import _lines, _text, line_px_for
from .pick_and_crop import whole_fit
from .screen_furniture import CHANNEL_PX, cut_of, furniture, size_of
from .screen_furniture import at as place_at
from .screen_picture import at as screen_at
from .stills import envelope_aspect, still_of, survives, weight_of
from .wall_ceiling import ceiling as _ceiling
from .wall_head import HAIRLINE_GAP_PX, _head


@dataclass(frozen=True)
class _Slot:
    """A crop slot's box, as `whole_fit` reads it: origin, width and height."""

    x: int
    y: int
    w: int
    h: int


@dataclass(frozen=True)
class Wall:
    """What one wall measured and drew: its screens, the clips that left it, and its reasons."""

    primitives: list[Primitive]
    placed: list[str] = field(default_factory=list)
    short: list[str] = field(default_factory=list)
    reasons: list[Reason] = field(default_factory=list)
    height_px: int = 0


def _normalise(weights: Sequence[float]) -> list[float]:
    return [max(0.0, one) for one in weights]


def _picture(
    style: Style,
    item: ItemFacts,
    cell: tuple[int, int, int, int],
    *,
    spec: WallSpec,
    reason: list[Reason],
) -> list[Primitive]:
    """One screen's still: the form its box needs, its own pixels as the ceiling, whole when
    its words matter.

    The file is the ladder's, never the one the payload happened to name (`screen_picture.at`):
    a box that needs 634 px gets `sddefault`, not the 320 px `mqdefault` drawn twice its size. A
    still whose mattering words no crop of this cell keeps prints its own rectangle inside it
    (`pick_and_crop.whole_fit`), the cell's ground taking the rest.
    """
    picture = item.picture
    screen = screen_at(style, item, cell, max_factor=spec.max_factor)
    if picture is None or screen is None:
        return []
    reason.extend(screen.reasons)
    drawn = (screen.x, screen.y, screen.w, screen.h)
    scale = screen.scale
    slot = _Slot(0, 0, drawn[2], drawn[3])
    whole = whole_fit(picture, slot, None)  # type: ignore[arg-type]
    if whole is not None:
        (whole_x, whole_y, whole_w, whole_h) = whole.box
        drawn = (
            drawn[0] + int(whole_x),
            drawn[1] + int(whole_y),
            int(whole_w),
            int(whole_h),
        )
        reason.append(whole.air)
        if scale.native_px is not None:
            # A whole fit is a different mode, so its factor is its own: the picture inside the
            # cell, both edges met, never the cover crop's larger one.
            whole_scale = stated(scale.native_px, (drawn[2], drawn[3]), fit="whole")
            scale = with_enlargement(whole_scale, of(picture))
    return [
        Primitive(
            type="picture",
            role="picture",
            x_px=max(0, drawn[0]),
            y_px=max(0, drawn[1]),
            w_px=max(1, drawn[2]),
            h_px=max(1, drawn[3]),
            src=screen.src,
            credit=picture.credit,
            picture_digest=source_digest(screen.src, picture),
            alt=picture.label or item.title,
            picture_item_id=item.item_id,
            item_id=item.item_id,
            group_id=f"wall:{item.item_id}",
            picture_scale=scale,
            picture_focal=screen.focal,
        )
    ]


def _content_aspect(item: ItemFacts) -> float:
    """The picture's own content aspect, not its file's container aspect."""
    picture = item.picture
    if picture is None:
        return 16 / 9
    capacity = of(picture).capacity
    width, height = content_size(capacity)
    if width and height:
        return width / height
    if capacity.px_w and capacity.px_h:
        return capacity.px_w / capacity.px_h
    return 16 / 9


def _label_word(spec: WallSpec, item: ItemFacts, channels: Mapping[str, int]) -> str:
    name = (getattr(item.creator, "name", "") or item.outlet or "").upper()
    number = channels.get(name, 1)
    return spec.channel_word.format(number=number, name=name)


def _wrapped_label(style: Style, word: str, width: int, size: int, spec: WallSpec) -> list:
    cut = cut_of(style, spec.meta_type, fallback="row-meta")
    return _lines(word, max(1, width), max(1, size), cut, 0.0, limit=None, balanced=True)


def _strip(
    style: Style,
    items: Sequence[ItemFacts],
    *,
    foot_px: int,
    channels: Mapping[str, int],
    box: tuple[int, int, int, int],
    top: int,
    height_px: int,
    spec: WallSpec,
    reason: list[Reason],
) -> tuple[list[Primitive], int, float]:
    """The short-clips strip: the screens the sheet had no room for, one frame each.

    Each frame is the picture's own content shape (a portrait short is not stretched into a
    landscape cell), and its label keeps the style's channel word. The strip negotiates the
    largest frame height at or above WallSpec.strip_px whose cells fill the measure: each
    cell is at least its frame and the narrowest width that wraps its label within
    WallSpec.strip_label_lines lines, and spare width is shared across the cells. A screen
    that cannot hold its label at the strip's floor is stated as overflow instead of drawn as
    a sliver.
    """
    x, _y, width, height = box
    out: list[Primitive] = []
    if not items or top + height_px > box[1] + height or height_px <= 0:
        return out, 0, 0.0
    aspects = [_content_aspect(item) for item in items]
    words = [_label_word(spec, item, channels) for item in items]
    gap = max(spec.label_gap_px, spec.mullion_px)
    timecode_size = size_of(style, spec.timecode_type, fallback="row-meta") or 11
    timecode_height = timecode_size + 2
    label_size = foot_px
    label_cut = cut_of(style, spec.meta_type, fallback="row-meta")
    max_lines = max(1, spec.strip_label_lines)
    title_size = max(11, min(12, size_of(style, spec.meta_type, fallback="row-meta") or 11))
    title_cut = cut_of(style, spec.title_type, fallback="cell-title")
    title_line_h = max(1, round(line_px_for("title", title_size)))

    def min_cell(word: str, frame_w: int) -> int:
        """The narrowest cell holding the frame and wrapping the label in max_lines lines."""
        if not word:
            return frame_w
        full = max(1, _lines(word, 10000, label_size, label_cut, 0.0)[0].width_px)
        start = max(frame_w, (full + max_lines - 1) // max_lines)
        for candidate in range(start, full + 1):
            if len(_wrapped_label(style, word, candidate, label_size, spec)) <= max_lines:
                return candidate
        return max(frame_w, full)

    chosen = None
    max_size = height_px - (label_size + 2) - title_line_h
    for size in range(max_size, spec.strip_px - 1, -1):
        frame_ws = [max(1, round(size * aspect)) for aspect in aspects]
        cell_ws_min = [
            min_cell(word, frame_w) for word, frame_w in zip(words, frame_ws, strict=True)
        ]
        available = width - gap * (len(items) - 1)
        if available < 1 or sum(cell_ws_min) > available:
            continue
        spare = available - sum(cell_ws_min)
        total_min = sum(cell_ws_min)
        cell_ws = [
            cell_w + (spare * cell_w) // total_min if total_min else cell_w
            for cell_w in cell_ws_min
        ]
        cell_ws[-1] += available - sum(cell_ws)
        line_lists = [
            _wrapped_label(style, word, cell_w, label_size, spec)
            for word, cell_w in zip(words, cell_ws, strict=True)
        ]
        if any(len(lines) > max_lines for lines in line_lists):
            continue
        label_h = max((len(lines) for lines in line_lists), default=1) * (label_size + 2)
        room = height_px - size - label_h
        title_rows = min(3, room // title_line_h)
        if title_rows < 1:
            continue
        titles = [
            _lines(
                item.title or "",
                max(1, cell_w),
                title_size,
                title_cut,
                0.0,
                limit=title_rows,
                ellipsis=True,
                balanced=True,
            )
            for item, cell_w in zip(items, cell_ws, strict=True)
        ]
        if any(not lines for item, lines in zip(items, titles, strict=True) if item.title or ""):
            continue
        chosen = (size, frame_ws, cell_ws, line_lists, label_h, titles)
        break
    if chosen is None:
        return out, 0, 0.0
    size, frame_ws, cell_ws, line_lists, label_h, titles = chosen
    cursor = x
    shown = 0
    minutes = 0.0
    for item, frame_w, cell_w, lines, title_lines in zip(
        items, frame_ws, cell_ws, line_lists, titles, strict=True
    ):
        frame_x = cursor + (cell_w - frame_w) // 2
        drawn = _picture(style, item, (frame_x, top, frame_w, size), spec=spec, reason=reason)
        out.extend(
            one.model_copy(update={"group_id": f"wall.strip:{item.item_id}"}) for one in drawn
        )
        out.append(
            place_at(
                _text(
                    "label",
                    weight_word(item, spec.weight),
                    x=0,
                    y=0,
                    w=frame_w - 6,
                    h=timecode_height,
                    size=timecode_size,
                    cut=cut_of(style, spec.timecode_type, fallback="row-meta"),
                    tone="paper",
                    align="right",
                    group=f"wall.strip:{item.item_id}",
                ),
                x=frame_x,
                y=top + size - 14,
            ).model_copy(update={"item_id": item.item_id})
        )
        word = " ".join(line.text for line in lines)
        out.append(
            place_at(
                _text(
                    "label",
                    word,
                    x=0,
                    y=0,
                    w=cell_w,
                    h=label_h,
                    size=label_size,
                    cut=label_cut,
                    tone="accent",
                    caps=True,
                    lines=[TextLine(text=line.text, width_px=line.width_px) for line in lines],
                    group=f"wall.strip:{item.item_id}",
                ),
                x=cursor,
                y=top + size,
            ).model_copy(update={"item_id": item.item_id})
        )
        if title_lines:
            out.append(
                place_at(
                    _text(
                        "title",
                        " ".join(line.text for line in title_lines),
                        x=0,
                        y=0,
                        w=cell_w,
                        h=title_line_h * len(title_lines),
                        size=title_size,
                        cut=title_cut,
                        tone="paper",
                        lines=[
                            TextLine(text=line.text, width_px=line.width_px) for line in title_lines
                        ],
                        group=f"wall.strip:{item.item_id}",
                    ),
                    x=cursor,
                    y=top + size + label_h,
                ).model_copy(update={"item_id": item.item_id})
            )
        cursor += cell_w + gap
        shown += 1
        minutes += weight_of(item, spec.weight)
    hidden = len(items) - shown
    reason.append(
        Reason(
            kind="layout",
            code="wall.strip",
            params={"frames": shown, "unshown": hidden, "px": size},
        )
    )
    return out, shown, minutes


def _fits(style: Style, words: str, width: int, size: int) -> bool:
    """Whether one line of these words prints inside this width at this size.

    A band's frame can be narrower than the channel it names: measured on 1 Dec's phone page,
    three 40 px frames carried three 80 px channel words and they printed over each other. The
    frame then keeps its picture and its timecode and names no channel — a word that does not fit
    its own frame is not printed (art-direction §5: nothing impossibly small, nothing over what it
    labels).
    """
    cut = cut_of(style, "screen-meta", fallback="label")
    rows = _lines(words, max(1, width), max(1, size), cut, 0.0, limit=1)
    return bool(rows) and rows[0].text.strip() == " ".join(words.split())


def channel_numbers(items: Sequence[ItemFacts]) -> dict[str, int]:
    """Each channel's number on this desk's dial: its own place in the order the desk prints.

    A broadcast screen states `CH 03 · NAME`, so the number is the channel's, never a constant
    in a page procedure: the first channel the desk shows is `01`, the next `02`. The feature
    page and the wall read this one function, so page one and page two never disagree about
    which channel is which.
    """
    numbers: dict[str, int] = {}
    for item in items:
        name = (getattr(item.creator, "name", "") or item.outlet or "").upper()
        if name and name not in numbers:
            numbers[name] = len(numbers) + 1
    return numbers


def _mullioned(cell: tuple[int, int, int, int], mullion: int) -> tuple[int, int, int, int]:
    """A screen inside its cell, the mullion's dark taken off its edges: the wall's hairlines."""
    if mullion <= 0:
        return cell
    gap = max(1, mullion)
    x, y, width, height = cell
    return (x + gap // 2, y + gap // 2, max(1, width - gap), max(1, height - gap))


def wall(
    style: Style,
    facts: Mapping[str, ItemFacts],
    ids: Sequence[str],
    *,
    box: tuple[int, int, int, int],
    spec: WallSpec,
    frame: Frame,
    cuts: Mapping[str, object] | None = None,
    desk_id: str = "",
    share: tuple[int, int] = (1, 1),
) -> Wall:
    """The wall: every item that earns a screen, sized by the spec's weight fact.

    `share` is the wall's own place in the desk's pages — `(how many, which one)` — so a wall
    that runs over two pages states the page it is on in its running head. `cuts` is the plane's
    type cuts, kept in the signature for the desk that hands them over and read by no screen: a
    cell's words take their faces from the row's type names (`WallSpec.title_type`), so a screen
    never sets type from a cut it did not ask for.
    """
    screen_floor = spec.floor_px.get(frame.frame_id, min(spec.floor_px.values(), default=120))
    items = [facts[one] for one in ids if one in facts and facts[one].picture is not None]
    reasons: list[Reason] = []
    if not items:
        return Wall(primitives=[], reasons=reasons)
    channels = channel_numbers(items)
    # The head's room is taken before the layout (it never moves), and its words are filled in
    # after it: the count is the screens the sheet really seats, not the tape it was handed.
    _, head_px = _head(
        style, frame, box, spec=spec, screens=len(items), minutes=0.0, share=share, reason=[]
    )
    box = (box[0], box[1] + head_px, box[2], max(1, box[3] - head_px))
    weights = _normalise([weight_of(one, spec.weight) or 1.0 for one in items])
    # The material's shape comes first: each frame is as wide as its own picture's envelope at
    # the row's height, so the wall never crops a screen to fill a cell it does not fit and no
    # cell holds the air a smaller picture left (ADR-0121: the layout changes to the material).
    stills = [still_of(item, margin=spec.envelope_margin) for item in items]
    untrusted = [one for one in stills if one is not None and not one.trusted]
    if untrusted:
        # The crop law does not trust the subject of these stills, so the wall crops them from
        # the centre and says once how many, never a reason per picture.
        reasons.append(
            Reason(
                kind="layout",
                code="crop.subject_untrusted",
                params={"count": len(untrusted), "crop": "centre"},
            )
        )
    aspects = [envelope_aspect(still) if still is not None else 16 / 9 for still in stills]
    caps = [_ceiling(spec, one) for one in items]
    foot_px = size_of(style, spec.meta_type, fallback="row-meta") or CHANNEL_PX
    # The band is where a screen prints when no row can hold it, so half the row's floor is its own
    # floor: enough height for a picture and its channel word, never a 20 px sliver.
    band_floor = round(screen_floor / 2 / max(1e-6, max(aspects))) + foot_px + 2
    frames, used, band_h = _board(
        aspects,
        caps,
        weights,
        box,
        least_px=screen_floor,
        caption_px=spec.caption_px,
        size_floor=spec.size_floor,
        row_floor_share=spec.row_floor_share,
        gap_px=spec.mullion_px,
        band_floor_px=band_floor,
    )
    seated_bottom = max(
        (one[1] + one[3] for one in frames if one is not None),
        default=box[1] - spec.caption_px,
    )
    room = box[1] + box[3] - (seated_bottom + spec.caption_px + HAIRLINE_GAP_PX)
    if any(one is None for one in frames) and room < band_floor:
        # The band needs a screen's own floor to be a band and not three stamps (1 Dec phone: 40 px
        # frames under 80 px words). The sheet yields a row so the tape can print: the page never
        # reports success with a band nobody can read.
        shorter = (box[0], box[1], box[2], max(1, box[3] - band_floor))
        frames, used, band_h = _board(
            aspects,
            caps,
            weights,
            shorter,
            least_px=screen_floor,
            caption_px=spec.caption_px,
            size_floor=spec.size_floor,
            row_floor_share=spec.row_floor_share,
            gap_px=spec.mullion_px,
            band_floor_px=band_floor,
        )
    unseated = [aspects[index] for index, one in enumerate(frames) if one is None]
    if unseated and any(aspect < 1 for aspect in unseated):
        # why: a portrait strip screen needs room for its frame and label · ADR-0121
        reserve = min(
            max(round(screen_floor), spec.strip_px) + foot_px + 36,
            max(0, box[3] - screen_floor),
        )
        if reserve > 0:
            shorter = (box[0], box[1], box[2], max(1, box[3] - reserve))
            trial, trial_used, trial_band = _board(
                aspects,
                caps,
                weights,
                shorter,
                least_px=screen_floor,
                caption_px=spec.caption_px,
                size_floor=spec.size_floor,
                row_floor_share=spec.row_floor_share,
                gap_px=spec.mullion_px,
                band_floor_px=band_floor,
            )
            if sum(1 for one in trial if one is not None) >= sum(
                1 for one in frames if one is not None
            ):
                frames, used, band_h = trial, trial_used, trial_band
    # Keep the head and sheet at the offered top; unfilled room belongs below the sheet.
    # The negotiation: a frame is one screen, and a picture takes the largest frame its crop
    # envelope survives. A picture no frame can hold prints whole on that frame's mat
    # (`crop.fit_whole`), never a crop that cuts a face or a word.
    order = sorted(
        (index for index, one in enumerate(frames) if one is not None),
        key=lambda index: -(frames[index][2] * frames[index][3]),  # type: ignore[index]
    )
    assignment: dict[int, int] = {}
    taken: set[int] = set()
    moved = 0
    for index, still in enumerate(stills):
        if frames[index] is None:
            continue
        for cell_index in order:
            if cell_index in taken:
                continue
            cell = frames[cell_index]
            if cell is None:
                continue
            if still is None or survives(cell, still, spec.envelope_tolerance):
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
    strip_items: list[ItemFacts] = []
    for index, item in enumerate(items):
        cell = frames[assignment.get(index, -1)] if index in assignment else frames[index]
        if cell is None:
            strip_items.append(item)
            continue
        if index not in assignment:
            reasons.append(
                Reason(
                    kind="layout",
                    code="crop.fit_whole",
                    params={"item": item.item_id},
                )
            )
        if cell[2] < screen_floor or cell[3] < 1:
            # A screen the sheet could only give less than the row's floor is not dropped from the
            # page: it prints in the band at the foot, which is what the band is for (`strip_px`:
            # "so a clip under the floor still prints on the page").
            short.append(item.item_id)
            strip_items.append(item)
            continue
        placed.append(item.item_id)
        screen = _mullioned(cell, spec.mullion_px)
        caption = (cell[0], cell[1] + cell[3], cell[2], spec.caption_px)
        primitives.extend(_picture(style, item, screen, spec=spec, reason=reasons))
        primitives.extend(
            furniture(
                style,
                item,
                screen,
                caption,
                spec=spec,
                channel=channels.get(
                    (getattr(item.creator, "name", "") or item.outlet or "").upper(), 1
                ),
                reason=reasons,
            )
        )
    # The screens the sheet had no room for keep their place on the tape: they print as a
    # short-clips strip under it, at the strip's own floor, so no clip of the night vanishes.
    # The band at the foot prints the screens a full row could not hold, at the height the sheet
    # and the band chose together (`_board`), so the page fills its measure and no screen is
    # stretched across the width to meet a margin. Its top is measured from the lowest frame the
    # sheet seated, not from the sheet's own height: a band placed on a summed height overlapped
    # the last row's pictures and captions on the 1 Dec wall (found on the size_floor 0.25 shot).
    seated_bottom = max(
        (one[1] + one[3] for one in frames if one is not None),
        default=box[1] - spec.caption_px,
    )
    strip_top = seated_bottom + spec.caption_px + HAIRLINE_GAP_PX
    # The band's height is the one the sheet chose, its stated floor, and never more room than the
    # page has left: a band the page cannot hold is no band (`wall.overflow` states the screens).
    left_room = max(0, box[1] + box[3] - strip_top)
    strip_room = left_room if strip_items else max(0, min(max(spec.strip_px, band_h), left_room))
    band, band_shown, band_minutes = _strip(
        style,
        strip_items,
        foot_px=foot_px,
        channels=channels,
        box=box,
        top=strip_top,
        height_px=strip_room,
        spec=spec,
        reason=reasons,
    )
    primitives.extend(band)
    # The page is full when the sheet and the band under it fill the room between them: the air a
    # wall still leaves is stated, never hidden (`wall.air`).
    filled = used + (HAIRLINE_GAP_PX + strip_room if band else 0)
    if filled and box[3] - filled > filled * 0.05:
        reasons.append(
            Reason(
                kind="layout",
                code="wall.air",
                params={"px": int(box[3] - filled), "screens": len(placed)},
            )
        )
    if band_shown < len(strip_items):
        # A screen the page could not seat, even in its band: the page says so, names the row that
        # could hold it (a second page is `WallSpec.pages`), and the colophon prints the count. A
        # screen is never dropped without a reason the reader can read.
        reasons.append(
            Reason(
                kind="layout",
                code="wall.overflow",
                params={
                    "shown": band_shown,
                    "unshown": len(strip_items) - band_shown,
                    "pages": spec.pages,
                    "band_px": strip_room,
                    "floor_px": screen_floor,
                },
            )
        )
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
    head, _room = _head(
        style,
        frame,
        (box[0], box[1] - head_px, box[2], box[3]),
        spec=spec,
        screens=len(placed) + band_shown,
        minutes=sum(weight_of(facts[one], spec.weight) for one in placed) + band_minutes,
        share=share,
        reason=reasons,
    )
    bottom = max((one.y_px + one.h_px for one in [*head, *primitives]), default=box[1])
    spare = max(0, box[1] + box[3] - bottom)
    if spare >= 16 and primitives:
        head_bottom = max((one.y_px + one.h_px for one in head), default=box[1])
        content_top = min(one.y_px for one in primitives)
        shift = spare // 2
        if content_top - head_bottom + shift <= 0.10 * frame.height_px:
            primitives = [one.model_copy(update={"y_px": one.y_px + shift}) for one in primitives]
    return Wall(
        primitives=[*head, *primitives],
        placed=placed,
        short=short,
        reasons=reasons,
        height_px=box[3],
    )
