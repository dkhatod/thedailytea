"""A desk's remainder as a photographer's proof sheet (D137).

The reader's tape for the day, laid on the light table: the desk's own stills as strips of
film, three frames to a strip (two where a third would print under the readable floor), each
frame's number, channel and stated running time printed on the film base in the accent, and
the title with its channel and minutes on paper under the strip. One frame is pulled off the
roll as a darkroom print — larger, with a paper border and its crop marks — and its strip cell
is left as a frame cut from the negative: film base, its frame line, and `SELECT` in the edge
print. A last strip the roll does not fill ends on unexposed film, which reads as the end of
the roll and not as a hole.

One responsibility: this module owns the sheet's grid. The dispatch (which desk prints a
sheet, and on which pages) belongs to `continuation.py`; the words are the style's; a frame's
shape is the two blocks `proof-frame` and `proof-caption`. Nothing here names a desk, a
channel or a video source: a desk states `sheet: true` in `desks.json` and prints this page.

Two facts are measured, never assumed:

- **The still's pixels hold its box.** A frame is drawn through the block's picture part,
  which clamps every detail picture to its own native width, so a frame is never enlarged past
  its file, and the print is clamped the same way at its own size.
- **A letterbox is trimmed, and the trim is stated.** A video's frame is 16:9 whatever file the
  source handed over; a still whose stated pixels are 4:3 (`hqdefault`, 480x360, the picture in
  a black-banded frame) prints into a 16:9 box, and the plan states the bars' share with
  `yt.letterbox_trimmed`, so nobody reads the crop as a lost subject.
"""

from __future__ import annotations

from collections.abc import Mapping, Sequence
from dataclasses import dataclass, replace

from app.curated.contracts.common import Reason
from app.curated.contracts.facts import ItemFacts
from app.curated.contracts.form_route import FormTokenValues
from app.curated.contracts.minutes import clock_text
from app.curated.contracts.page_plan import Primitive
from app.curated.contracts.picture_facts import of
from app.curated.contracts.style import Frame, Style
from app.curated.typeset import Cut

from .block_layout import height_of, render
from .blocks import BlockContext
from .continuation import _channel
from .form_primitives import _lines, _text
from .write import parts_primitives

#: The two blocks a sheet is drawn from: a frame (its still and its edge print) and the words
#: on paper under the strip.
FRAME_BLOCK = "proof-frame"
CAPTION_BLOCK = "proof-caption"

#: The film base's own furniture, in px (the sheet's drawing, like a row's own CELL_GAP_PX).
PAD_PX = 40
PAD_NARROW_PX = 22
GAP_PX = 10
HOLE_PX = 7
HOLE_GAP_PX = 10
HOLE_BAND_PX = 13
#: The band under the frames that carries the edge print, between two hole rows.
EDGE_BAND_PX = 15
EDGE_PX = 13
STRIP_GAP_PX = 16
CAPTION_GAP_PX = 6
PRINT_BORDER_PX = 16
#: A print's paper is deeper at the foot than at the head, as a darkroom print dries.
PRINT_FOOT_PX = 26
#: The film base the print is laid on: the table's own dark surface.
PRINT_MAT_PX = 6
#: The lift under a print: the band a print casts down and right on the table.
PRINT_LIFT_PX = 5
#: The most a print may take of the page's measure: a print laid on a table, not a page.
PRINT_SHARE = 0.55
PRINT_MARK_PX = 9
PRINT_GAP_PX = 12
#: The most air the sheet puts between two of its blocks: past it the page reads as a hole.
MAX_GAP_PX = 48

#: The narrowest a frame may print: under it a still stops reading as a picture, so the sheet
#: drops to two frames a strip (the owner's phone rule, D141).
MIN_CELL_PX = 110

#: A video's frame is 16:9; a strip states it, so a still of another shape prints as a frame.
FRAME_SHRINK = 9 / 16


def _bottom(parts: Sequence[Primitive]) -> int:
    """The deepest y a run of page primitives reaches."""
    return max((one.y_px + one.h_px for one in parts), default=0)


def _at(one: Primitive, **fields: object) -> Primitive:
    """A primitive at another place: the page's own model, copied with the fields it changes."""
    return one.model_copy(update=fields)


@dataclass(frozen=True)
class Sheet:
    """What one proof sheet measured and drew: its parts, its frames and its reasons."""

    primitives: list[Primitive]
    printed: int
    across: int
    reasons: list[Reason]
    height_px: int


def _channel_line(item: ItemFacts) -> str:
    """A frame's foot on paper: its channel and its stated minutes, never the source's name."""
    return " · ".join(one for one in (_channel(item), _fact_line_short(item)) if one)


def _fact_line_short(item: ItemFacts) -> str:
    """The stated running time, in its own words: the edge print's third column and the foot.

    A source that states its own second prints it (`36:46`, `contracts/minutes.py::clock_text`);
    one that states only minutes keeps the minute line (`37 min`), so a version fetched
    before the source stated a second reads as it always read.
    """
    length = item.length
    if length is None or length.source != "stated" or length.value <= 0:
        return ""
    if length.seconds is not None:
        return clock_text(length.seconds)
    return f"{int(length.value)} min"


def _frame_width(item: ItemFacts, want: int) -> int:
    """The width a frame may draw: the cell, or the still's own pixels when they are smaller."""
    capacity = of(item.picture).capacity if item.picture is not None else None
    native = capacity.px_w if capacity is not None else None
    return min(want, native) if native else want


def _still_parts(
    style: Style,
    item: ItemFacts,
    *,
    width: int,
    cuts: Mapping[str, Cut],
    edge: str,
) -> tuple[list[object], int, float]:
    """One frame's parts: its still and its edge print, on the film base.

    Returns the parts, the frame's height and the share of the picture a letterbox lost. The
    block draws both; this measures the frame's own shape, which a block cannot know: a video's
    frame is 16:9 whatever file the source handed over, so a 4:3 still prints into a 16:9 box
    and the bars crop away.
    """
    parts = render(
        style,
        FRAME_BLOCK,
        BlockContext(
            values={"sheet.edge": edge},
            item=None,
            picture=item.picture,
            picture_stated=True,
        ),
        width,
        cuts,
    )
    still = next((one for one in parts if one.type == "picture"), None)
    if still is None:
        return [], 0, 0.0
    height = round(width * FRAME_SHRINK)
    trimmed = 0.0
    if still.height_px > height:
        trimmed = round(1 - height / still.height_px, 3)
    shift = still.height_px - height
    out = [
        replace(one, height_px=height) if one is still else replace(one, y_px=one.y_px - shift)
        for one in parts
    ]
    return out, height, trimmed


def _edge_print(style: Style, text: str, *, x: int, y: int, width: int) -> Primitive:
    """The edge print: film furniture on the sprocket band, small tracked caps in paper."""
    return _text(
        "label",
        text,
        x=x,
        y=y,
        w=width,
        h=EDGE_PX,
        size=8,
        cut=style.types["label"].cut,
        tone="paper",
        caps=True,
        tracking=1.1,
    )


def _edge_word(style: Style, item: ItemFacts, number: str, *, select: bool, width: int = 0) -> str:
    """The edge print's words: the frame's number, its channel and its stated running time.

    A film's edge print is one line: on a narrow frame the time gives way first, then the
    channel, so the print never wraps into the frame or the caption below it.
    """
    word = style.labels.get("sheet.edge", "{number}  {channel}  {time}")
    channel = (_channel(item) or "").upper()
    time = _fact_line_short(item).upper()
    mark = f" · {style.labels.get('sheet.select', 'SELECT')}" if select else ""
    for text in (
        word.format(number=number, channel=channel, time=time) + mark,
        word.format(number=number, channel=channel, time="").strip() + mark,
        f"{number}{mark}",
    ):
        if not width or _one_line(style, text, width):
            return text
    return f"{number}{mark}"


def _one_line(style: Style, text: str, width: int) -> bool:
    """Whether the edge print's words break on one line at the frame's own measure."""
    spec = style.types["more-source"]
    lines = _lines(text, width, spec.size_px or 12, spec.cut, spec.tracking_px or 0.0, limit=1)
    return bool(lines) and lines[0].text.strip() == " ".join(text.split())


def _caption(style: Style, item: ItemFacts, *, width: int) -> list[Primitive]:
    """The words on paper under one frame: the title in two lines, the channel and minutes."""
    size = 13 if width < 220 else 14
    cut = style.types["cell-title"].cut
    lines = _lines(item.title or "", width, size, cut, 0.0, limit=2)
    out = [
        _text(
            "title",
            " ".join(one.text for one in lines),
            x=0,
            y=0,
            w=width,
            h=size * len(lines) + 2,
            size=size,
            cut=cut,
            lines=list(lines),
        )
    ]
    out.append(
        _text(
            "label",
            _channel_line(item),
            x=0,
            y=out[0].h_px + CAPTION_GAP_PX,
            w=width,
            h=12,
            size=11,
            cut=style.types["row-meta"].cut,
            tone="soft",
        )
    )
    return out


def _band(width: int, top: int, height: int) -> Primitive:
    """The film base: one black band the frames and their edge prints stand on."""
    return Primitive(
        type="rule", role="rule", x_px=0, y_px=top, w_px=width, h_px=height, tone="ink"
    )


def _mark(x: int, y: int, w: int, h: int, tone: str = "soft") -> Primitive:
    """One drawn line: a sprocket hole, a frame line, a crop mark, a print's border."""
    return Primitive(  # type: ignore[arg-type]
        type="rule", role="rule", x_px=x, y_px=y, w_px=w, h_px=h, tone=tone
    )


def _holes(width: int, y: int) -> list[Primitive]:
    """One row of sprocket holes punched in the film base: the strip's own furniture."""
    step = HOLE_PX + HOLE_GAP_PX
    count = max(1, (width - 2 * HOLE_GAP_PX) // step)
    left = (width - (count * step - HOLE_GAP_PX)) // 2
    return [_mark(left + index * step, y, HOLE_PX, HOLE_PX, "stock") for index in range(count)]


def _frame_parts(
    style: Style,
    item: ItemFacts,
    *,
    width: int,
    cuts: Mapping[str, Cut],
    edge: str,
    still: bool = True,
) -> tuple[list[object], int, float]:
    """One frame's block, measured: its still and the edge print, at a 16:9 frame."""
    parts = render(
        style,
        FRAME_BLOCK,
        BlockContext(
            values={"sheet.edge": edge},
            item=None,
            picture=item.picture if still else None,
            picture_stated=True,
        ),
        width,
        cuts,
    )
    picture = next((one for one in parts if one.type == "picture"), None)
    if picture is None:
        return parts, 0, 0.0
    height = round(width * FRAME_SHRINK)
    trimmed = 0.0
    if picture.height_px > height:
        trimmed = round(1 - height / picture.height_px, 3)
    shift = picture.height_px - height
    out = [
        replace(one, height_px=height) if one is picture else replace(one, y_px=one.y_px - shift)
        for one in parts
    ]
    return out, height, trimmed


def _strip(
    style: Style,
    facts: Mapping[str, ItemFacts],
    ids: Sequence[str],
    *,
    width: int,
    pad: int,
    top: int,
    first: int,
    select: str,
    across: int,
    cuts: Mapping[str, Cut],
) -> tuple[list[Primitive], int, list[Reason]]:
    """One strip: `across` frames on the film base, their captions on paper under it.

    The base carries two rows of sprocket holes and, between the frames' foot and the lower
    row, the edge print: the frame's number, its channel and its stated running time, small
    tracked caps in the paper's own colour. A cell the roll does not reach is unexposed film,
    which reads as the end of the roll.
    """
    cell = (width - 2 * pad - GAP_PX * (across - 1)) // across
    band = HOLE_BAND_PX if width > 520 else 9
    frames = [facts[one] for one in ids if one in facts]
    reasons: list[Reason] = []
    cells: list[tuple[int, list[object], int]] = []
    for index in range(across):
        x = pad + index * (cell + GAP_PX)
        if index >= len(frames):
            cells.append((x, [], 0))
            continue
        item = frames[index]
        number = f"{first + index:02d}"
        cut_cell = item.item_id == select
        parts, height, trimmed = _frame_parts(
            style,
            item,
            width=cell,
            cuts=cuts,
            edge="",
        )
        if trimmed:
            reasons.append(
                Reason(
                    kind="layout",
                    code="yt.letterbox_trimmed",
                    params={"item": item.item_id, "share": trimmed},
                )
            )
        cells.append((x, parts, height))
        if cut_cell:
            reasons.append(
                Reason(
                    kind="layout",
                    code="sheet.selected_from",
                    params={"item": item.item_id, "frame": number},
                )
            )
    frame_h = max((height_of(parts) for _x, parts, _h in cells), default=0)
    frame_h = int(frame_h) or round(cell * FRAME_SHRINK)
    base_h = band + frame_h + EDGE_BAND_PX + band
    out: list[Primitive] = [_band(width, top, base_h)]
    out.extend(_holes(width, top + 2))
    out.extend(_holes(width, top + band + frame_h + EDGE_BAND_PX + 2))
    caption_h = 0
    for index, (x, parts, height) in enumerate(cells):
        frame_top = top + band
        if index >= len(frames):
            out.append(_mark(x, frame_top, cell, frame_h, "soft"))
            continue
        item = frames[index]
        cut_cell = item.item_id == select
        written, _deep = parts_primitives(parts, x, frame_top, cell)
        out.extend(
            _at(one, item_id=item.item_id, group_id=f"sheet:{item.item_id}") for one in written
        )
        if cut_cell:
            # The frame stays on the strip as the print's reference: its line drawn round it,
            # its edge print saying SELECT. The print above carries the picture and the words.
            out.append(_mark(x, frame_top, cell, 1, "paper"))
            out.append(_mark(x, frame_top + frame_h - 1, cell, 1, "paper"))
            out.append(_mark(x, frame_top, 1, frame_h, "paper"))
            out.append(_mark(x + cell - 1, frame_top, 1, frame_h, "paper"))
        out.append(
            _at(
                _edge_print(
                    style,
                    _edge_word(style, item, f"{first + index:02d}", select=cut_cell, width=cell),
                    x=x,
                    y=frame_top + frame_h + 3,
                    width=cell,
                ),
                item_id=item.item_id,
                group_id=f"sheet:{item.item_id}",
            )
        )
        del height
        caption = _caption(style, item, width=cell)
        cap_top = top + base_h + CAPTION_GAP_PX
        out.extend(
            _at(one, x_px=x, y_px=cap_top + one.y_px, item_id=item.item_id)
            for one in caption
            if not cut_cell
        )
        if not cut_cell:
            caption_h = max(caption_h, _bottom(caption))
    return out, base_h + CAPTION_GAP_PX + caption_h, reasons


def _print(
    style: Style,
    item: ItemFacts,
    *,
    width: int,
    top: int,
    number: str,
    cuts: Mapping[str, Cut],
) -> tuple[list[Primitive], int, list[Reason], int]:
    """The darkroom print: the sheet's strongest frame, laid on the table.

    A print is paper: a thin border, a lift casting down and right, the picture, four L-shaped
    crop marks ten px off its corners, and the words under it on the print's own left edge.
    """
    width = _frame_width(item, width)
    height = round(width * FRAME_SHRINK)
    border = PRINT_BORDER_PX
    mark = PRINT_MARK_PX
    left = mark + border
    y = top + mark + border
    parts, _still_h, trimmed = _frame_parts(style, item, width=width, cuts=cuts, edge="")
    out: list[Primitive] = [
        # The lift: the print does not lie flat on the table, and the reader draws no shadow.
        _mark(
            left - border + PRINT_LIFT_PX,
            y - border + PRINT_LIFT_PX,
            width + 2 * border,
            height + 2 * border,
            "mat",
        ),
        _mark(left - border, y - border, width + 2 * border, height + 2 * border, "paper"),
    ]
    written, _deep = parts_primitives(parts, left, y, width)
    out.extend(_at(one, item_id=item.item_id, group_id=f"sheet:{item.item_id}") for one in written)
    out.append(_mark(left, y, width, 1, "soft"))
    out.append(_mark(left, y + height - 1, width, 1, "soft"))
    out.append(_mark(left, y, 1, height, "soft"))
    out.append(_mark(left + width - 1, y, 1, height, "soft"))
    # L-shaped crop marks, ten px off the corners, as a darkroom's registration strokes.
    reach = 14
    for corner_x, step in ((left - mark, 1), (left + width + mark, -1)):
        out.append(_mark(corner_x if step == 1 else corner_x - reach, y - mark, reach, 1, "ink"))
        out.append(_mark(corner_x, y - mark, 1, reach, "ink"))
        out.append(
            _mark(corner_x if step == 1 else corner_x - reach, y + height + mark, reach, 1, "ink")
        )
        out.append(_mark(corner_x, y + height + mark - reach, 1, reach, "ink"))
    cap_top = y + height + border + mark + PRINT_GAP_PX
    caption = _caption(style, item, width=max(width, width + 2 * border))
    out.extend(
        _at(
            one,
            x_px=left + one.x_px,
            y_px=cap_top + one.y_px,
            item_id=item.item_id,
            group_id=f"sheet:{item.item_id}",
        )
        for one in caption
    )
    reasons = []
    if trimmed:
        reasons.append(
            Reason(
                kind="layout",
                code="yt.letterbox_trimmed",
                params={"item": item.item_id, "share": trimmed},
            )
        )
    total = cap_top - top + _bottom(caption)
    return out, total, reasons, width + 2 * left


def _strongest(items: Sequence[ItemFacts]) -> tuple[ItemFacts, dict[str, object]]:
    """The frame that earns the print: the sharpest picture at the strongest rank.

    A print is a picture, so the desk's rank alone does not choose it: a two-minute talking
    head at rank 1 is not the night's strongest photograph. The score is the source's measured
    sharpness (0..1) and the desk's own rank order, and it is stated with the reason.
    """
    best = items[0]
    best_score = -1.0
    best_fields: dict[str, object] = {}
    for index, item in enumerate(items):
        capacity = of(item.picture).capacity if item.picture is not None else None
        sharpness = capacity.sharpness if capacity is not None else None
        rank = round(1 - index / max(1, len(items) - 1), 3)
        score = round(0.6 * (sharpness or 0.0) + 0.4 * rank, 3)
        if score > best_score:
            best, best_score = item, score
            best_fields = {
                "sharpness": round(sharpness, 3) if sharpness is not None else "unstated",
                "rank": index + 1,
                "score": score,
            }
    return best, best_fields


def _tape_word(style: Style, minutes: int) -> str:
    """The roll's stated running time, in the style's own words."""
    hours, rest = divmod(minutes, 60)
    if hours:
        return style.labels.get("sheet.tape.hours", "{hours} h {minutes} min of tape").format(
            hours=hours, minutes=rest
        )
    return style.labels.get("sheet.tape.minutes", "{minutes} min of tape").format(minutes=rest)


def _kicker(
    style: Style, items: Sequence[ItemFacts], *, frame: Frame, token: FormTokenValues, count: int
) -> Primitive:
    """The sheet's own line: how many frames this page prints and how much tape they are."""
    # The kicker starts on the measure, in the paper's own kicker face: the desk's title x.
    x = frame.margin_left_px
    size = style.types["label"].size_px or 12
    minutes = sum(
        int(one.length.value)
        for one in items
        if one.length is not None and one.length.source == "stated" and one.length.value > 0
    )
    word = style.labels.get("sheet.kicker", "The proof sheet · {count} more to watch").format(
        count=count
    )
    text = f"{word}  ·  {_tape_word(style, minutes)}" if minutes else word
    return _text(
        "label",
        text,
        x=x,
        y=0,
        w=frame.width_px - 2 * x,
        h=size + 6,
        size=size,
        cut=style.types["label"].cut,
        tone="soft",
        caps=True,
        tracking=style.types["label"].tracking_px,
    )


def proof_sheet(
    style: Style,
    facts: Mapping[str, ItemFacts],
    ids: Sequence[str],
    *,
    head: bool = True,
    pulled: str | None = None,
    frame: Frame,
    token: FormTokenValues,
    cuts: Mapping[str, Cut],
    top: int,
    foot: int,
    first_number: int,
) -> Sheet | None:
    """One desk's remainder as a proof sheet, from `top` down to the page's `foot`.

    The count band is measured, not guessed: the print is laid on the table first, then whole
    strips while they end above the foot. A frame the page cannot hold is reported, never
    silently dropped.
    """
    items = [
        facts[one]
        for one in ids
        if one in facts and facts[one].picture is not None and facts[one].title
    ]
    if not items:
        return None
    width = frame.width_px
    pad = PAD_PX if width > 520 else PAD_NARROW_PX
    across = 3
    while across > 1 and (width - 2 * pad - GAP_PX * (across - 1)) // across < MIN_CELL_PX:
        across -= 1
    reasons: list[Reason] = []
    # Every block of the sheet, measured at its place, then spaced over the page: a light table
    # is laid out by hand, so the room the sheet does not use stands between its prints and
    # never as a dead foot.
    blocks: list[tuple[list[Primitive], int]] = []
    kicker_h = 0
    if head:
        probe = _kicker(style, items, frame=frame, token=token, count=len(items))
        kicker_h = probe.h_px
        blocks.append(([_at(probe, y_px=0)], kicker_h))

    # The print is pulled once, from the roll's strongest frame; a later page of the same sheet
    # continues the strips and prints no second print.
    select, strength = (
        _strongest(items)
        if pulled is None
        else (
            next((one for one in items if one.item_id == pulled), items[0]),
            {},
        )
    )
    placed: list[Primitive] = []
    used = 0
    if head:
        print_w = _frame_width(select, min(width - 2 * pad, round((width - 2 * pad) * PRINT_SHARE)))
        placed, used, print_reasons, outer = _print(
            style, select, width=print_w, top=0, number=f"{first_number:02d}", cuts=cuts
        )
        shift = max(0, (width - outer) // 2)
        placed = [_at(one, x_px=one.x_px + shift) for one in placed]
        reasons.extend(print_reasons)
        reasons.append(
            Reason(
                kind="layout",
                code="sheet.print",
                params={
                    "item": select.item_id,
                    "frame": f"{first_number:02d}",
                    "px": print_w,
                    "upscale": "none",
                    **strength,
                },
            )
        )
        blocks.append((placed, used))

    printed = 0
    strips: list[tuple[list[Primitive], int]] = []
    while printed < len(items):
        chunk = items[printed : printed + across]
        parts, height, strip_reasons = _strip(
            style,
            facts,
            [one.item_id for one in chunk],
            width=width,
            pad=pad,
            top=0,
            first=first_number + printed,
            select=select.item_id,
            across=across,
            cuts=cuts,
        )
        reasons.extend(strip_reasons)
        strips.append((parts, height))
        printed += len(chunk)
        if len(chunk) < across:
            reasons.append(
                Reason(
                    kind="layout",
                    code="sheet.short_strip",
                    params={"cells": len(chunk), "across": across},
                )
            )
    blocks.extend(strips)
    # Fill the page: keep whole strips while they end above the foot, then spend the room that
    # is left on the gaps between the sheet's blocks, never past a stated ceiling.
    gap = PRINT_GAP_PX
    kept = 0
    height_sum = 0
    for _parts, depth in blocks:
        extra = gap if kept else 0
        if top + height_sum + extra + depth > foot:
            break
        height_sum += extra + depth
        kept += 1
    if not kept:
        return None
    blocks = blocks[:kept]
    if head:
        kept_strips_now = max(0, len(blocks) - 2)
        carried = sum(
            len({one.item_id for one in parts if one.item_id})
            for parts, _depth in blocks[len(blocks) - kept_strips_now :]
        )
        stated = _kicker(style, items, frame=frame, token=token, count=carried)
        blocks[0] = ([_at(stated, y_px=0)], kicker_h)
    spare = foot - top - height_sum
    gaps = max(1, len(blocks) - 1)
    extra = max(0, min(MAX_GAP_PX - gap, spare // gaps))
    out: list[Primitive] = []
    cursor = top
    for index, (parts, depth) in enumerate(blocks):
        if index:
            cursor += gap + extra
        out.extend(_at(one, y_px=one.y_px + cursor) for one in parts)
        cursor += depth
    # The frames the page prints are the ones its strips name, the cut cell included.
    kept_strips = max(0, len(blocks) - (2 if head else 0))
    printed = sum(
        len({one.item_id for one in parts if one.item_id})
        for parts, _depth in blocks[len(blocks) - kept_strips :]
    )
    unplaced = len(items) - printed
    if unplaced:
        reasons.append(Reason(kind="layout", code="sheet.unplaced", params={"frames": unplaced}))
    reasons.append(
        Reason(
            kind="layout",
            code="sheet.band",
            params={
                "frames": printed,
                "strips": kept_strips,
                "across": across,
                "unplaced": unplaced,
            },
        )
    )
    return Sheet(
        primitives=out,
        printed=printed,
        across=across,
        reasons=reasons,
        height_px=cursor - top,
    )
