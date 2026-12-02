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
from app.curated.contracts.picture_crop_rules import mattering, subject_trust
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
    """The one reading of a picture's facts: pixels, sharpness, subject and its trust.

    The trust and the words are the crop law's own (`contracts/picture_crop_rules.py`), read
    through its two predicates rather than re-decided here: `subject_trust` says whether a crop
    may move to the subject, and `mattering` says which lettering a crop must keep. A wall that
    keeps its own copy of either rule is a second rule, and the two drift.
    """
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
    trust = subject_trust(picture)
    lettering = bool(mattering(picture))
    return Still(
        url=picture.url,
        native_px=native,
        sharpness=capacity.sharpness,
        focus=focus,
        #: A picture whose words matter is printed whole; the crop law says so or it does not.
        lettering=lettering,
        #: A stated, trusted subject may be cropped to it; an untrusted one keeps the frame.
        trusted=trust.trusted,
        envelope=envelope_of(focus, lettering, margin),
    )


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
#: The share of a row's own height below which the page does not squeeze a row: its frames go
#: to the strip under the sheet instead of printing as postage stamps.
ROW_FLOOR_SHARE = 0.62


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


def _sheet(
    order: Sequence[int],
    aspects: Sequence[float],
    caps: Sequence[float],
    box: tuple[int, int, int, int],
    *,
    hold: int,
    least_px: int,
    caption_px: int,
) -> tuple[list[tuple[int, int, int, int] | None], int, int]:
    """One candidate contact sheet at `hold` frames a row: its screens, its fill and its count.

    A screen is a picture with its words under it, never over it: the caption takes the foot of
    the cell on the page's own ground, so the still's own lettering is never covered (art-
    direction §5: a title card prints as an object, and a crop keeps clear of a word). The
    picture's height is what justifies the row, and never more than the file can fill.
    """
    x, y, width, height = box
    frames: list[tuple[int, int, int, int] | None] = [None for _one in aspects]
    rows = [list(order[at : at + hold]) for at in range(0, len(order), hold)]
    justified = [width / max(1e-6, sum(aspects[one] for one in row)) for row in rows]
    top = y
    filled = 0
    count = 0
    for row, wanted in zip(rows, justified, strict=True):
        room = height - (top - y)
        cap = min(caps[one] for one in row)
        picture_h = max(1, round(min(wanted, cap)))
        row_h = picture_h + caption_px
        if room < row_h:
            picture_h = max(1, min(round(room) - caption_px, round(cap)))
            row_h = picture_h + caption_px
            if room < caption_px + 24 or picture_h * max(aspects[one] for one in row) < least_px:
                continue
            if picture_h < min(wanted, cap) * ROW_FLOOR_SHARE:
                # A row the page can only half fit is not a row: its screens keep their size
                # and print in the strip under the sheet, where the reader still meets them.
                continue
        total = sum(aspects[one] for one in row)
        whole_row = picture_h >= wanted
        taken = 0.0
        for index in row:
            left = round(x + width * taken / total) if whole_row else round(x + picture_h * taken)
            taken += aspects[index]
            right = round(x + width * taken / total) if whole_row else round(x + picture_h * taken)
            frames[index] = (left, top, max(1, right - left), picture_h)
            count += 1
        top += row_h
        filled = top - y
        if top - y >= height:
            break
    return frames, filled, count


def _board(
    aspects: Sequence[float],
    caps: Sequence[float],
    weights: Sequence[float],
    box: tuple[int, int, int, int],
    *,
    least_px: int,
    caption_px: int,
) -> tuple[list[tuple[int, int, int, int] | None], int]:
    """A contact sheet: screens at their pictures' own shapes, filled to the page.

    The heaviest screen leads (the desk's own rank, weighted by its fact) and every candidate
    number-per-row is laid out, the one that fills the page with the most screens winning
    (`filled`, then `count`). Nothing here is random, so both frames of a night agree and the
    same material always gives the same wall.

    Returns one picture's box per id (None for a screen that prints in the strip) and the
    height the sheet took. A screen's caption box is that box's foot: `caption_px` under it.
    """
    width, height = box[2], box[3]
    if not aspects or width <= 0 or height <= 0:
        return [None for _one in aspects], 0
    order = sorted(range(len(aspects)), key=lambda index: (-weights[index], index))
    best: tuple[list[tuple[int, int, int, int] | None], int, int] = ([], 0, 0)
    for hold in range(1, len(aspects) + 1):
        frames, filled, count = _sheet(
            order,
            aspects,
            caps,
            box,
            hold=hold,
            least_px=least_px,
            caption_px=caption_px,
        )
        if (filled, count) > (best[1], best[2]):
            best = (frames, filled, count)
    frames, filled, _count = best
    return frames, filled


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
    capacity = of(picture).capacity
    native = capacity.px_w or width
    native_h = capacity.px_h or height
    # A screen never draws above its still's own pixels, on either axis: the cell is the
    # screen's room, and the file is its ceiling.
    drawn_w = min(width, int(native * spec.max_factor))
    drawn_h = min(height, int(native_h * spec.max_factor))
    if drawn_w < width or drawn_h < height:
        reason.append(
            Reason(
                kind="layout",
                code="wall.pixel_cap",
                params={"item": item.item_id, "px": drawn_w, "py": drawn_h},
            )
        )
    from app.curated.contracts.picture_scale import stated

    box = (
        x + (width - drawn_w) // 2,
        y + (height - drawn_h) // 2,
        drawn_w,
        drawn_h,
    )
    slot = _Slot(0, 0, box[2], box[3])
    whole = whole_fit(picture, slot, None)  # type: ignore[arg-type]
    if whole is not None:
        (whole_x, whole_y, whole_w, whole_h) = whole.box
        box = (
            box[0] + int(whole_x),
            box[1] + int(whole_y),
            int(whole_w),
            int(whole_h),
        )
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
                _clock(weight_of(item, spec.weight)),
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


def _clock(minutes: float) -> str:
    """A running time as a screen prints it: `1:04`, `36:46` reads as minutes:seconds only if
    the source states seconds, and it does not — so a long one prints hours and minutes."""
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
) -> list[Primitive]:
    """The short-clips strip: the screens the sheet had no room for, one frame each.

    A wall that cannot seat every clip of the night does not lose them: they run as a strip
    under it, at one stated height, each frame the clip's own shape and its running time on the
    frame. The strip is the last line of the page, so a long night still reads to its end.
    """
    x, _y, width, height = box
    out: list[Primitive] = []
    if not items or top + height_px > box[1] + height:
        return out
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
        drawn = _picture(
            style, item, (cursor, top, frame_w, size), spec=spec, cuts={}, reason=reason
        )
        # The strip's frames are its own: a test, a critic or the colophon can tell a clip the
        # sheet seated from one that had to wait for the strip under it.
        out.extend(
            one.model_copy(update={"group_id": f"wall.strip:{item.item_id}"}) for one in drawn
        )
        out.append(
            _at(
                _text(
                    "label",
                    _clock(weight_of(item, spec.weight)),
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
    return out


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
    total = _clock(minutes)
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
    cuts: Mapping[str, Cut],
    desk_id: str = "",
    share: tuple[int, int] = (1, 1),
) -> Wall:
    """The wall: every item that earns a screen, sized by the spec's weight fact.

    `share` is the wall's own place in the desk's pages — `(how many, which one)` — so a wall
    that runs over two pages states the page it is on in its running head.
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
    caps = [
        (still.native_px[1] * spec.max_factor) if still is not None and still.native_px else 1e6
        for still in stills
    ]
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
    if spare > 8:
        shift = spare // 2
        frames = [
            None if one is None else (one[0], one[1] + shift, one[2], one[3]) for one in frames
        ]
        used += shift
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
        primitives.extend(_picture(style, item, screen, spec=spec, cuts=cuts, reason=reasons))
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
    strip = _strip(
        style,
        strip_items,
        box=box,
        top=box[1] + used + HAIRLINE_GAP_PX,
        height_px=spec.strip_px,
        spec=spec,
        reason=reasons,
    )
    primitives.extend(strip)
    if used and box[3] - used > used * 0.05:
        # A contact sheet uses its page: the air it could not fill is stated, never hidden.
        reasons.append(
            Reason(
                kind="layout",
                code="wall.air",
                params={"px": int(box[3] - used), "screens": len(placed)},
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
        screens=len(placed),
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
