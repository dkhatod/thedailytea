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
from app.curated.contracts.page_plan import Primitive, TextLine
from app.curated.contracts.picture_facts import PictureCapacity, of
from app.curated.contracts.picture_scale import stated
from app.curated.contracts.style import Frame, Style

from .film_words import weight_word
from .form_primitives import _lines, _text
from .pick_and_crop import whole_fit
from .picture_width import offered
from .screen_picture import at as screen_at
from .screen_picture import content_h
from .sheet import _board
from .stills import envelope_aspect, still_of, survives, weight_of


@dataclass(frozen=True)
class _Slot:
    """A crop slot's box, as `whole_fit` reads it: origin, width and height."""

    x: int
    y: int
    w: int
    h: int


#: A cell's furniture, in px: the lower-third's pad, the timecode's inset and its size.
PAD_PX = 7
CHANNEL_PX = 8
TIMECODE_PX = 11
TITLE_GAP_PX = 3
MIN_TITLE_PX = 11
MAX_TITLE_PX = 22
#: The air between the wall's running head and its first row of screens.
HAIRLINE_GAP_PX = 12
#: The most lines a screen's lower-third sets: a chyron names the clip, it does not print it.
_LINE_LIMIT = 3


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
            scale = stated(scale.native_px, (drawn[2], drawn[3]), fit="whole")
    return [
        Primitive(
            type="picture",
            role="picture",
            x_px=max(0, drawn[0]),
            y_px=max(0, drawn[1]),
            w_px=max(1, drawn[2]),
            h_px=max(1, drawn[3]),
            src=screen.src,
            alt=picture.label or item.title,
            picture_item_id=item.item_id,
            item_id=item.item_id,
            group_id=f"wall:{item.item_id}",
            picture_scale=scale,
            picture_focal=screen.focal,
        )
    ]


def _ceiling(spec: WallSpec, item: ItemFacts) -> float:
    """The tallest a screen for this item may print: its largest copy's own content pixels.

    The stated 320x180 still was the ceiling before, so no screen could be taller than 180 px on
    a 1019 px page and the sheet could not fill the measure. The ceiling is what the source
    publishes (`offered`), and a picture it states no size for is bounded by the cell alone.
    """
    picture = item.picture
    if picture is None:
        return 1e6
    capacity: PictureCapacity = of(offered(picture)).capacity
    height = content_h(capacity)
    return float(height) * spec.max_factor if height else 1e6


def _caption(
    style: Style, item: ItemFacts, width: int, height: int, spec: WallSpec
) -> tuple[int, list[str], str]:
    """The largest title a screen's caption strip can set: its size, its lines, its cut.

    The words never shave: the title drops a size at one step and one line at the next, and a
    screen keeps its channel and its timecode alone only when no readable size fits
    (`wall.caption_fit`).
    """
    cut = _cut_of(style, spec.title_type, fallback="cell-title")
    size = max(MIN_TITLE_PX, min(MAX_TITLE_PX, height // 9))
    # The reader's face draws wider than the committed metrics (the same gap the film title
    # hits), so a line fitted to the full measure still runs past its box: the caption fits
    # to a stated share of it.
    measure = max(1, int((width - 2 * PAD_PX) * spec.caption_fit_share))
    while size >= MIN_TITLE_PX:
        lines = _lines(item.title or "", measure, size, cut, 0.0, limit=_LINE_LIMIT)
        band = (size + 2) * len(lines) + TITLE_GAP_PX + CHANNEL_PX + 4 + 2 * PAD_PX
        if lines and band <= height:
            return size, [one.text for one in lines], cut
        size -= 2
    return 0, [], cut


def _furniture(
    style: Style,
    item: ItemFacts,
    cell: tuple[int, int, int, int],
    caption: tuple[int, int, int, int],
    *,
    spec: WallSpec,
    channel: int,
    reason: list[Reason],
) -> list[Primitive]:
    """One screen's furniture: a timecode in its picture's corner, its words under the picture.

    A control room states a timecode in every screen's corner and names the channel under the
    frame. The words stand on the page's own ground, never over the still: a thumbnail's burned-
    in title is the still's own art, and a caption bar laid over the foot of the picture hides
    exactly the words the clip is selling (art-direction §5, and the 1 Dec wall hid
    "COMMERCIAL RESUPPLY SERVICES 25" under its own chyron).
    """
    x, y, width, _height = cell
    out: list[Primitive] = []
    if spec.timecode and width >= MIN_TITLE_PX * 6:
        out.append(
            _text(
                "label",
                weight_word(item, spec.weight),
                x=x + PAD_PX,
                y=y + PAD_PX,
                w=width - 2 * PAD_PX,
                h=TIMECODE_PX + 2,
                size=TIMECODE_PX,
                cut=_cut_of(style, spec.timecode_type, fallback="row-meta"),
                tone="paper",
                align="right",
                group=f"wall:{item.item_id}",
            ).model_copy(update={"item_id": item.item_id})
        )
    if spec.caption == "none":
        return out
    cx, cy, cw, ch = caption
    # The screen's own hairline: the frame's foot, so the words read as a caption under a
    # frame and the sheet has the mullions a contact sheet has.
    out.append(
        Primitive(
            type="rule",
            role="rule",
            x_px=cx,
            y_px=cy,
            w_px=cw,
            h_px=1,
            tone="mid",
            item_id=item.item_id,
            group_id=f"wall:{item.item_id}",
        )
    )
    size, lines, cut = _caption(style, item, cw, ch, spec)
    if not lines:
        reason.append(
            Reason(
                kind="layout",
                code="wall.caption_fit",
                params={"item": item.item_id, "mode": "none", "px": cw},
            )
        )
        out.append(
            _text(
                "label",
                spec.channel_word.format(
                    number=channel, name=(getattr(item.creator, "name", "") or "").upper()
                ),
                x=cx + PAD_PX,
                y=cy + 3,
                w=cw - 2 * PAD_PX,
                h=CHANNEL_PX + 2,
                size=CHANNEL_PX,
                cut=_cut_of(style, spec.meta_type, fallback="row-meta"),
                tone="accent",
                caps=True,
                group=f"wall:{item.item_id}",
            ).model_copy(update={"item_id": item.item_id})
        )
        return out
    cursor = cy + 3
    name = (getattr(item.creator, "name", "") or item.outlet or "").upper()
    out.append(
        _text(
            "label",
            spec.channel_word.format(number=channel, name=name),
            x=cx + PAD_PX,
            y=cursor,
            w=cw - 2 * PAD_PX,
            h=CHANNEL_PX + 2,
            size=CHANNEL_PX,
            cut=_cut_of(style, spec.meta_type, fallback="row-meta"),
            tone="accent",
            caps=True,
            group=f"wall:{item.item_id}",
        ).model_copy(update={"item_id": item.item_id})
    )
    cursor += CHANNEL_PX + 2
    out.append(
        _text(
            "title",
            " ".join(lines),
            x=cx + PAD_PX,
            y=cursor,
            w=cw - 2 * PAD_PX,
            h=(size + 2) * len(lines),
            size=size,
            cut=cut,
            lines=[TextLine(text=one, width_px=cw - 2 * PAD_PX) for one in lines],
            tone="paper",
            group=f"wall:{item.item_id}",
        ).model_copy(update={"item_id": item.item_id})
    )
    return out


def _at(one: Primitive, *, x: int, y: int) -> Primitive:
    """A primitive placed at its cell's own corner."""
    return one.model_copy(update={"x_px": max(0, x), "y_px": max(0, y)})


def _total_word(minutes: float) -> str:
    """The sheet's total as one word: hours and minutes, `3:04`, summed from the desk's weights.

    This is the only time this page adds up — the total of what the wall shows — so it is the
    sheet's own word and not a stated running time (`film_words.fact_line_short` prints those,
    and a screen's corner reads it). A total of minutes has no seconds to claim.
    """
    whole = int(minutes)
    hours, rest = divmod(whole, 60)
    return f"{hours}:{rest:02d}" if hours else f"{rest}:00"


def _strip(
    style: Style,
    items: Sequence[ItemFacts],
    *,
    box: tuple[int, int, int, int],
    top: int,
    height_px: int,
    spec: WallSpec,
    reason: list[Reason],
) -> tuple[list[Primitive], int]:
    """The short-clips strip: the screens the sheet had no room for, one frame each.

    A wall that cannot seat every clip of the night does not lose them: they run as a strip
    under it, at one stated height, each frame the clip's own shape and its running time on the
    frame. The strip is the last line of the page, so a long night still reads to its end.
    """
    x, _y, width, height = box
    out: list[Primitive] = []
    if not items or top + height_px > box[1] + height:
        return out, 0
    aspects = []
    for item in items:
        still = still_of(item, margin=spec.envelope_margin)
        aspects.append(envelope_aspect(still) if still is not None else 16 / 9)
    size = height_px
    cursor = x
    shown = 0
    for item, aspect in zip(items, aspects, strict=True):
        frame_w = max(1, round(size * aspect))
        if cursor + frame_w > x + width:
            break
        drawn = _picture(style, item, (cursor, top, frame_w, size), spec=spec, reason=reason)
        # The strip's frames are its own: a test, a critic or the colophon can tell a clip the
        # sheet seated from one that had to wait for the strip under it.
        out.extend(
            one.model_copy(update={"group_id": f"wall.strip:{item.item_id}"}) for one in drawn
        )
        out.append(
            _at(
                _text(
                    "label",
                    weight_word(item, spec.weight),
                    x=0,
                    y=0,
                    w=frame_w - 6,
                    h=12,
                    size=9,
                    cut=_cut_of(style, spec.meta_type, fallback="row-meta"),
                    tone="paper",
                    align="right",
                ),
                x=cursor,
                y=top + size - 14,
            )
        )
        cursor += frame_w + 2
        shown += 1
    hidden = len(items) - shown
    reason.append(
        Reason(
            kind="layout",
            code="wall.strip",
            params={"frames": shown, "unshown": hidden, "px": size},
        )
    )
    return out, shown


def _cut_of(style: Style, name: str, *, fallback: str) -> str:
    """The cut a type row names, or the fallback row's: a face is never written in code here."""
    row = style.types.get(name) or style.types[fallback]
    return row.cut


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


def _head(
    style: Style,
    frame: Frame,
    box: tuple[int, int, int, int],
    *,
    spec: WallSpec,
    screens: int,
    minutes: float,
    share: tuple[int, int],
    reason: list[Reason],
) -> tuple[list[Primitive], int]:
    """The wall's running head: how many screens, how much time, and the page it stands on.

    A contact sheet states its roll and a control room states its tally: the head is the wall's
    own furniture, so the reader knows what the page is before reading a single caption. It is
    the style's words (`style.labels["wall.head"]`), never a sentence in Python.
    """
    x, y, width, _height = box
    size = 10
    lines = int(share[0])
    total = _total_word(minutes)
    words = style.labels.get("wall.head", "{screens} screens · {total} to watch").format(
        screens=screens, total=total
    )
    if lines > 1:
        words = f"{words} · {share[1]}/{lines}"
    reason.append(
        Reason(
            kind="layout",
            code="wall.head",
            params={"screens": screens, "minutes": round(minutes, 1), "pages": lines},
        )
    )
    head = [
        _text(
            "label",
            words,
            x=x,
            y=y,
            w=width,
            h=size + 4,
            size=size,
            cut=_cut_of(style, spec.head_type, fallback="label"),
            tone="accent",
            caps=True,
            tracking=2.0,
        ),
        Primitive(
            type="rule",
            role="rule",
            x_px=x,
            y_px=y + size + 8,
            w_px=width,
            h_px=1,
            tone="ink",
            group_id="wall:head",
        ),
    ]
    return head, size + 8 + HAIRLINE_GAP_PX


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
    frames, used = _board(
        aspects, caps, weights, box, least_px=screen_floor, caption_px=spec.caption_px
    )
    if any(one is None for one in frames):
        # The clips the sheet had no room for print as the strip under it, so the sheet gives
        # the strip its room first: the page never loses a clip of the night to arithmetic.
        strip_box = (box[0], box[1], box[2], max(1, box[3] - spec.strip_px - HAIRLINE_GAP_PX))
        frames, used = _board(
            aspects,
            caps,
            weights,
            strip_box,
            least_px=screen_floor,
            caption_px=spec.caption_px,
        )
    # The sheet stands in the middle of the room it could not fill: a contact sheet printed on
    # a page has a margin above and below it, never a hole under it. The air is stated.
    spare = max(0, box[3] - used)
    shift = spare // 2 if spare > 8 else 0
    if shift:
        # The head travels with the sheet: a running head stands over its own frames, never
        # stranded at the top of a page whose sheet begins further down.
        frames = [
            None if one is None else (one[0], one[1] + shift, one[2], one[3]) for one in frames
        ]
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
            if still is None or survives(frames[cell_index], still, spec.envelope_tolerance):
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
            short.append(item.item_id)
            continue
        placed.append(item.item_id)
        screen = _mullioned(cell, spec.mullion_px)
        caption = (cell[0], cell[1] + cell[3], cell[2], spec.caption_px)
        primitives.extend(_picture(style, item, screen, spec=spec, reason=reasons))
        primitives.extend(
            _furniture(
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
    # The band at the foot takes the room the sheet could not use: the screens a full row cannot
    # hold print there at the height the page has left, so the wall fills its measure instead of
    # leaving a third of it dark below a smaller row (`spec.strip_px` is the band's floor).
    strip_top = box[1] + used + HAIRLINE_GAP_PX
    strip_room = max(spec.strip_px, box[1] + box[3] - strip_top)
    band, band_shown = _strip(
        style,
        strip_items,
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
        (box[0], box[1] - head_px + shift, box[2], box[3]),
        spec=spec,
        screens=len(placed) + band_shown,
        minutes=sum(weight_of(facts[one], spec.weight) for one in placed),
        share=share,
        reason=reasons,
    )
    return Wall(
        primitives=[*head, *primitives],
        placed=placed,
        short=short,
        reasons=reasons,
        height_px=box[3],
    )
