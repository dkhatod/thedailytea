"""Measured wall parts: a screen's picture, the fitted strip, and measured captions.

The wall asks for one picture at a box (`_picture`) and for the strip under it when the sheet
has no room (`_strip`). Both read the still's content aspect and the row's measured caption
height, so a portrait short prints a readable frame in the band and a title never ellipsizes
while a line is still free. The procedure in `flow/wall.py` keeps the layout and the laws.
"""

from __future__ import annotations

from collections.abc import Mapping, Sequence
from dataclasses import dataclass
from math import ceil

from app.curated.contracts.common import Reason
from app.curated.contracts.facts import ItemFacts
from app.curated.contracts.page_plan import Primitive, TextLine
from app.curated.contracts.picture_facts import content_size, of
from app.curated.contracts.picture_provenance import source_digest
from app.curated.contracts.picture_scale import stated, with_enlargement
from app.curated.contracts.style import Style
from app.curated.contracts.wall_spec import WallSpec

from .film_words import weight_word
from .form_primitives import _lines, _text, line_px_for
from .pick_and_crop import whole_fit
from .screen_furniture import CHANNEL_PX, PAD_PX, cut_of, size_of
from .screen_furniture import at as place_at
from .screen_picture import at as screen_at
from .stills import weight_of


@dataclass(frozen=True)
class _Slot:
    """A crop slot's box, as `whole_fit` reads it: origin, width and height."""

    x: int
    y: int
    w: int
    h: int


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


def _wrapped_label(style: Style, word: str, width: int, size: int, spec: WallSpec) -> list:
    cut = cut_of(style, spec.meta_type, fallback="row-meta")
    tracking = spec.strip_label_tracking_px or 0.0
    return _lines(word, max(1, width), max(1, size), cut, tracking, limit=None)


def _strip_words(
    spec: WallSpec, items: Sequence[ItemFacts], channels: Mapping[str, int]
) -> list[tuple[str, str | None]]:
    out: list[tuple[str, str | None]] = []
    for item in items:
        name = (getattr(item.creator, "name", "") or item.outlet or "").upper()
        number = channels.get(name, 1)
        full = spec.channel_word.format(number=number, name=name)
        short = (
            spec.strip_short_word.format(number=number, name=name)
            if spec.strip_short_word is not None
            else None
        )
        out.append((full, short))
    return out


def _label_need(
    style: Style,
    choices: tuple[str, str | None],
    frame_w: int,
    label_size: int,
    label_cut: str,
    spec: WallSpec,
) -> int:
    """The narrowest cell holding the frame and one label variant in the allowed lines."""
    max_lines = max(1, spec.strip_label_lines)
    tracking = spec.strip_label_tracking_px or 0.0
    needs: list[int] = []
    for word in choices:
        if not word:
            continue
        full = max(1, _lines(word, 10000, label_size, label_cut, tracking, limit=None)[0].width_px)
        if max_lines == 1:
            needs.append(full)
            continue
        start = max(1, (full + max_lines - 1) // max_lines)
        found = full
        for candidate in range(start, full + 1):
            if len(_wrapped_label(style, word, candidate, label_size, spec)) <= max_lines:
                found = candidate
                break
        needs.append(found)
    if not needs:
        return frame_w
    return max(frame_w, min(needs))


def _label_for(
    style: Style,
    choices: tuple[str, str | None],
    cell_w: int,
    label_size: int,
    spec: WallSpec,
) -> list | None:
    max_lines = max(1, spec.strip_label_lines)
    for word in choices:
        if not word:
            continue
        lines = _wrapped_label(style, word, cell_w, label_size, spec)
        if lines and len(lines) <= max_lines:
            return lines
    return None


def _strip_cells(
    style: Style,
    words: Sequence[tuple[str, str | None]],
    frame_ws: Sequence[int],
    available: int,
    label_size: int,
    label_cut: str,
    spec: WallSpec,
) -> list[int] | None:
    if available < 1:
        return None
    gap = max(spec.label_gap_px, spec.mullion_px)
    total_available = available - gap * (len(frame_ws) - 1)
    if total_available < 1:
        return None
    cell_ws_min = [
        _label_need(style, choices, frame_w, label_size, label_cut, spec)
        for choices, frame_w in zip(words, frame_ws, strict=True)
    ]
    if sum(cell_ws_min) > total_available:
        return None
    spare = total_available - sum(cell_ws_min)
    total_min = sum(cell_ws_min)
    cell_ws = [
        cell_w + (spare * cell_w) // total_min if total_min else cell_w for cell_w in cell_ws_min
    ]
    cell_ws[-1] += total_available - sum(cell_ws)
    return cell_ws


def _strip_fields(style: Style, spec: WallSpec, foot_px: int) -> tuple[int, str, str, int, int]:
    label_size = foot_px
    label_cut = cut_of(style, spec.meta_type, fallback="row-meta")
    title_size = max(11, min(12, size_of(style, spec.meta_type, fallback="row-meta") or 11))
    title_cut = cut_of(style, spec.title_type, fallback="cell-title")
    title_line_h = max(1, round(line_px_for("title", title_size)))
    return label_size, label_cut, title_cut, title_size, title_line_h


def _strip_choice(
    style: Style,
    items: Sequence[ItemFacts],
    *,
    foot_px: int,
    channels: Mapping[str, int],
    width: int,
    height_px: int,
    spec: WallSpec,
    portrait_floor_px: int = 0,
) -> tuple | None:
    if not items or height_px <= 0:
        return None
    aspects = [_content_aspect(item) for item in items]
    words = _strip_words(spec, items, channels)
    label_size, label_cut, title_cut, title_size, title_line_h = _strip_fields(style, spec, foot_px)
    min_size = spec.strip_px
    if portrait_floor_px > 0:
        for aspect in aspects:
            if aspect < 1:
                min_size = max(min_size, ceil(portrait_floor_px / max(1e-6, aspect)))
    max_size = height_px - (label_size + 2) - title_line_h
    if max_size < min_size:
        return None
    for size in range(max_size, min_size - 1, -1):
        frame_ws = [max(1, round(size * aspect)) for aspect in aspects]
        cell_ws = _strip_cells(style, words, frame_ws, width, label_size, label_cut, spec)
        if cell_ws is None:
            continue
        line_lists = [
            _label_for(style, choices, cell_w, label_size, spec)
            for choices, cell_w in zip(words, cell_ws, strict=True)
        ]
        if any(lines is None for lines in line_lists):
            continue
        label_h = max((len(lines) for lines in line_lists if lines), default=1) * (label_size + 2)
        room = height_px - size - label_h
        titles: list[list] = []
        if spec.strip_fit_title:
            for item, cell_w in zip(items, cell_ws, strict=True):
                lines = _lines(
                    item.title or "",
                    max(1, cell_w),
                    title_size,
                    title_cut,
                    0.0,
                    limit=None,
                    balanced=True,
                )
                if (item.title or "").strip() and not lines:
                    titles = []
                    break
                titles.append(lines)
            if len(titles) != len(items):
                continue
            needed = max((len(lines) for lines in titles), default=0)
            if needed and room < needed * title_line_h:
                continue
        else:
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
                )
                for item, cell_w in zip(items, cell_ws, strict=True)
            ]
            missing = any(
                not lines for item, lines in zip(items, titles, strict=True) if item.title or ""
            )
            if missing:
                continue
        return (size, frame_ws, cell_ws, line_lists, label_h, titles)
    return None


def _strip_min_height(
    style: Style,
    items: Sequence[ItemFacts],
    *,
    foot_px: int,
    channels: Mapping[str, int],
    width: int,
    spec: WallSpec,
    portrait_floor_px: int = 0,
) -> int | None:
    """The least height at which every strip frame and its whole title print."""
    if not items:
        return 0
    aspects = [_content_aspect(item) for item in items]
    words = _strip_words(spec, items, channels)
    label_size, label_cut, title_cut, title_size, title_line_h = _strip_fields(style, spec, foot_px)
    min_size = spec.strip_px
    if portrait_floor_px > 0:
        for aspect in aspects:
            if aspect < 1:
                min_size = max(min_size, ceil(portrait_floor_px / max(1e-6, aspect)))
    frame_ws = [max(1, round(min_size * aspect)) for aspect in aspects]
    cell_ws = _strip_cells(style, words, frame_ws, width, label_size, label_cut, spec)
    if cell_ws is None:
        return None
    line_lists = [
        _label_for(style, choices, cell_w, label_size, spec)
        for choices, cell_w in zip(words, cell_ws, strict=True)
    ]
    if any(lines is None for lines in line_lists):
        return None
    label_h = max((len(lines) for lines in line_lists if lines), default=1) * (label_size + 2)
    rows = 0
    if spec.strip_fit_title:
        for item, cell_w in zip(items, cell_ws, strict=True):
            lines = _lines(
                item.title or "",
                max(1, cell_w),
                title_size,
                title_cut,
                0.0,
                limit=None,
                balanced=True,
            )
            rows = max(rows, len(lines))
    else:
        rows = 1
    return min_size + label_h + rows * title_line_h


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
    portrait_floor_px: int = 0,
) -> tuple[list[Primitive], int, float]:
    """The short-clips strip: the screens the sheet had no room for, one frame each.

    Each frame is the picture's own content shape (a portrait short is not stretched into a
    landscape cell), and its label keeps the style's channel word. The strip negotiates the
    largest frame height at or above WallSpec.strip_px whose cells fill the measure: each
    cell is at least its frame and the narrowest width that carries its label within
    WallSpec.strip_label_lines lines, and spare width is shared across the cells. A screen
    that cannot hold its label and whole title at the strip's floor is stated as overflow
    instead of drawn as a sliver.
    """
    x, _y, width, height = box
    out: list[Primitive] = []
    if not items or top + height_px > box[1] + height or height_px <= 0:
        return out, 0, 0.0
    gap = max(spec.label_gap_px, spec.mullion_px)
    timecode_size = size_of(style, spec.timecode_type, fallback="row-meta") or 11
    timecode_height = timecode_size + 2
    label_size, label_cut, title_cut, title_size, title_line_h = _strip_fields(style, spec, foot_px)
    chosen = _strip_choice(
        style,
        items,
        foot_px=foot_px,
        channels=channels,
        width=width,
        height_px=height_px,
        spec=spec,
        portrait_floor_px=portrait_floor_px,
    )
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
                    tracking=spec.strip_label_tracking_px or None,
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


def _measured_caption_height(
    style: Style, item: ItemFacts, column_w: int, spec: WallSpec, max_px: int
) -> int:
    """The caption box this screen's own title needs at the row's column width.

    Same title size and measure the cell caption sets (`screen_furniture.cell_caption`); the
    height is the channel kicker and the title's full wrap, capped by the frame's stated
    caption height. A row then spends only the lines its titles really carry.
    """
    title = item.title or ""
    channel_px = size_of(style, spec.meta_type, fallback="row-meta") or CHANNEL_PX
    base = 3 + channel_px + 2
    if not title.strip():
        return min(max_px, base)
    cut = cut_of(style, spec.title_type, fallback="cell-title")
    floor = size_of(style, "label", fallback="row-meta") or 11
    ceiling = size_of(style, spec.title_type, fallback="cell-title") or 22
    size = max(floor, min(ceiling, max_px // 9))
    measure = max(1, int((column_w - 2 * PAD_PX) * spec.caption_fit_share))
    lines = _lines(title, measure, size, cut, 0.0, limit=None)
    line_h = round(line_px_for("title", size))
    needed = base + max(1, len(lines)) * line_h
    return max(1, min(max_px, needed))


def _balanced_title(
    style: Style,
    item: ItemFacts,
    primitive: Primitive,
    column_w: int,
    spec: WallSpec,
) -> Primitive:
    """The wall caption's title in balanced lines, keeping the line count and cut it had."""
    if primitive.type != "text" or primitive.role != "title" or not primitive.lines:
        return primitive
    title = item.title or ""
    if not title.strip():
        return primitive
    cut = primitive.cut or cut_of(style, spec.title_type, fallback="cell-title")
    size = primitive.size_px or size_of(style, "label", fallback="row-meta") or 11
    measure = max(1, int((column_w - 2 * PAD_PX) * spec.caption_fit_share))
    lines = _lines(
        title,
        measure,
        int(size),
        cut,
        0.0,
        limit=len(primitive.lines),
        ellipsis=True,
        balanced=True,
    )
    if not lines:
        return primitive
    return primitive.model_copy(
        update={"lines": [TextLine(text=line.text, width_px=line.width_px) for line in lines]}
    )
