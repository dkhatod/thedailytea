"""A screen's furniture: its caption, its channel and its corner timecode (the wall's cell).

One screen states four things beside its still — the channel's number and name, the clip's title
under the frame, and the running time in the picture's corner — and their **sizes are the style's
type rows** (`WallSpec.meta_type`, `title_type`, `timecode_type`), never numbers a page procedure
keeps. This module is that furniture for the wall; the band at the page's foot and the head above
it read the same two helpers, so no page sets a word at a size the designer did not state.

The words never shave: the caption steps the title down to the readable floor and cuts with an
explicit ellipsis when the whole title cannot fit beside its channel kicker; the kicker and the
title are never silently dropped for one another. Nothing here knows where a screen sits: the
caller passes the boxes.
"""

from __future__ import annotations

from app.curated.contracts.common import Reason
from app.curated.contracts.facts import ItemFacts
from app.curated.contracts.page_plan import Primitive, TextLine
from app.curated.contracts.style import Style
from app.curated.contracts.wall_spec import WallSpec

from .film_words import weight_word
from .form_primitives import _lines, _text, line_px_for

#: A cell's furniture, in px: the lower-third's pad, the timecode's inset and its size.
PAD_PX = 7
CHANNEL_PX = 8
TIMECODE_PX = 11
MIN_TITLE_PX = 11
MAX_TITLE_PX = 22
#: The most lines a screen's lower-third sets: a chyron names the clip, it does not print it.
_LINE_LIMIT = 3


def cell_caption(
    style: Style,
    item: ItemFacts,
    width: int,
    height: int,
    spec: WallSpec,
    *,
    channel_px: int = CHANNEL_PX,
) -> tuple[int, list[str], str, str]:
    """The largest title a screen's caption can set beside its channel: size, lines, cut, mode.

    Every tile keeps both its channel kicker and its title (blind F-001/F-002): the caption
    fits the largest title at the readable floor in the room the kicker leaves, and cuts only
    with an explicit ellipsis when the whole title cannot fit. The mode is channel when the
    whole title fits and channel-cut when the last line carries the ellipsis; a title is
    never silently dropped for its kicker.
    """
    cut = cut_of(style, spec.title_type, fallback="cell-title")
    ceiling = size_of(style, spec.title_type, fallback="cell-title") or MAX_TITLE_PX
    floor = size_of(style, "label", fallback="row-meta") or MIN_TITLE_PX
    size = max(floor, min(ceiling, height // 9))
    measure = max(1, int((width - 2 * PAD_PX) * spec.caption_fit_share))
    title = item.title or ""
    if not title.strip():
        return 0, [], cut, "none"
    while size >= floor:
        line_h = round(line_px_for("title", size))
        room = height - (3 + channel_px + 2)
        limit = min(_LINE_LIMIT, room // line_h)
        if limit < 1:
            size -= 2
            continue
        full = _lines(title, measure, size, cut, 0.0, limit=None, balanced=True)
        lines = _lines(
            title, measure, size, cut, 0.0, limit=limit, ellipsis=True, balanced=True
        )
        if not lines:
            return 0, [], cut, "none"
        mode = "channel-cut" if len(full) > limit else "channel"
        return size, [one.text for one in lines], cut, mode
    lines = _lines(title, measure, floor, cut, 0.0, limit=1, ellipsis=True, balanced=True)
    if not lines:
        return 0, [], cut, "none"
    return floor, [one.text for one in lines], cut, "channel-cut"


def furniture(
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
    channel_px = size_of(style, spec.meta_type, fallback="row-meta") or CHANNEL_PX
    timecode_px = size_of(style, spec.timecode_type, fallback="row-meta") or TIMECODE_PX
    out: list[Primitive] = []
    if spec.timecode and width >= MIN_TITLE_PX * 6:
        out.append(
            _text(
                "label",
                weight_word(item, spec.weight),
                x=x + PAD_PX,
                y=y + PAD_PX,
                w=width - 2 * PAD_PX,
                h=timecode_px + 2,
                size=timecode_px,
                cut=cut_of(style, spec.timecode_type, fallback="row-meta"),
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
    size, lines, cut, mode = cell_caption(style, item, cw, ch, spec, channel_px=channel_px)
    name = (getattr(item.creator, "name", "") or item.outlet or "").upper()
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
                spec.channel_word.format(number=channel, name=name),
                x=cx + PAD_PX,
                y=cy + 3,
                w=cw - 2 * PAD_PX,
                h=channel_px + 2,
                size=channel_px,
                cut=cut_of(style, spec.meta_type, fallback="row-meta"),
                tone="accent",
                caps=True,
                group=f"wall:{item.item_id}",
            ).model_copy(update={"item_id": item.item_id})
        )
        return out
    cursor = cy + 3
    out.append(
        _text(
            "label",
            spec.channel_word.format(number=channel, name=name),
            x=cx + PAD_PX,
            y=cursor,
            w=cw - 2 * PAD_PX,
            h=channel_px + 2,
            size=channel_px,
            cut=cut_of(style, spec.meta_type, fallback="row-meta"),
            tone="accent",
            caps=True,
            group=f"wall:{item.item_id}",
        ).model_copy(update={"item_id": item.item_id})
    )
    cursor += channel_px + 2
    if mode == "channel-cut":
        reason.append(
            Reason(
                kind="layout",
                code="wall.caption_fit",
                params={"item": item.item_id, "mode": "ellipsis", "px": cw},
            )
        )
    out.append(
        _text(
            "title",
            " ".join(lines),
            x=cx + PAD_PX,
            y=cursor,
            w=cw - 2 * PAD_PX,
            h=round(line_px_for("title", size)) * len(lines),
            size=size,
            cut=cut,
            lines=[TextLine(text=one, width_px=cw - 2 * PAD_PX) for one in lines],
            tone="paper",
            group=f"wall:{item.item_id}",
        ).model_copy(update={"item_id": item.item_id})
    )
    return out


def at(one: Primitive, *, x: int, y: int) -> Primitive:
    """A primitive placed at its cell's own corner."""
    return one.model_copy(update={"x_px": max(0, x), "y_px": max(0, y)})


def size_of(style: Style, name: str, *, fallback: str) -> int:
    """The size a type row states for this frame: the page sets the words at the designer's row.

    `FeatureSpec`/`WallSpec` name their rows (`head_type`, `meta_type`, `timecode_type`,
    `title_type`), so the sizes live in the style's type tokens and no page procedure keeps a
    number a designer would tune (law 2). An unstated row falls back to the fallback row's size,
    and a style that states neither keeps the page's own floor.
    """
    row = style.types.get(name) or style.types[fallback]
    size = getattr(row, "size_px", None)
    return int(size) if isinstance(size, int | float) and size > 0 else 0


def cut_of(style: Style, name: str, *, fallback: str) -> str:
    """The cut a type row names, or the fallback row's: a face is never written in code here."""
    row = style.types.get(name) or style.types[fallback]
    return row.cut
