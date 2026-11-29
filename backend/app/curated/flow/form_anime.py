"""The watch form's three parts: a sky lead, a full-bleed band, a gallery wall.

Coordinates are the frozen r7 frame; the phone uses its own contract height. This
module owns pixels, not art decisions: the editor named every franchise band.
"""

from __future__ import annotations

from collections.abc import Sequence

from app.curated.contracts.facts import Entry
from app.curated.contracts.form_grammar import FormDirection
from app.curated.contracts.form_route import RouteSelection
from app.curated.contracts.page_plan import Primitive, TextLine
from app.curated.contracts.picture_scale import stated
from app.curated.contracts.style import Frame, Style

from .form_primitives import (
    DISPLAY_TRACKING,
    MAST_TRACKING,
    PAPER_NAME,
    _desk,
    _floors,
    _ground,
    _kicker,
    _label,
    _lines,
    _meta,
    _native,
    _nested,
    _picture,
    _text,
    _width,
)


def _lead(
    frame: Frame,
    direction: FormDirection,
    style: Style,
    route: RouteSelection,
    rows: Sequence[Entry],
    franchise: str,
    height: int,
    total: int,
) -> list[Primitive]:
    """A banner sky, a native poster rising into the masthead, one cut numeral.

    Every coordinate and type size here is the frozen r7 frame, scaled only where
    the phone contract's own height differs. The words are laid into the art; no
    separate cream plate is drawn behind them.
    """
    floors = _floors(direction, route)
    entry = rows[0]
    narrow = frame.width_px < 500
    if narrow:
        mast_x, mast_y, mast_w = 16, 10, 170
        mast_size = floors.get("masthead_phone", 23)
        desk_x, desk_y, desk_w, desk_size = 196, 13, 178, 8
        title_x, title_y, title_w = 196, 190, 178
        title_sizes = (floors.get("title_phone", 20),)
        numeral_x, numeral_y = 100, 330
        numeral_w, numeral_h = 280, floors.get("phone_numeral", 275)
        numeral_size = floors.get("phone_numeral_size", 250)
        poster_x, poster_y, poster_limit = 12, -92, 366
    else:
        mast_x, mast_y, mast_w = 496, 18, 260
        mast_size = floors.get("masthead", 34)
        desk_x, desk_y, desk_w, desk_size = 496, 60, 260, 9
        title_x, title_y = 480, 190
        title_w = frame.width_px - title_x - 8
        title_sizes = (floors.get("title_a4", 42), floors.get("title_a4_second", 38))
        numeral_x, numeral_y = 350, 360
        numeral_w, numeral_h = 400, floors.get("numeral", 326)
        numeral_size = floors.get("numeral_size", 300)
        poster_x, poster_y, poster_limit = 20, -92, 460
    cut = "fraunces-600-opsz44"
    primitives: list[Primitive] = []
    ground = _ground(frame, direction, entry, "", height)
    if ground is not None:
        primitives.append(ground)
    cover = entry.picture
    if cover is not None and cover.url and not cover.missing and cover.px_w:
        poster_w = min(cover.px_w, poster_limit)
        poster_h = round(poster_w * (cover.px_h or poster_w) / cover.px_w)
        primitives.append(
            _picture(
                entry,
                cover,
                x=poster_x,
                y=poster_y,
                w=poster_w,
                h=poster_h,
                role="picture",
                slot="lead",
                franchise="",
                group=f"franchise:{franchise}",
            )
        )
    primitives.append(
        _text(
            "numeral",
            f"{entry.episode:02d}" if entry.episode is not None else "",
            x=numeral_x,
            y=numeral_y,
            w=numeral_w,
            h=numeral_h,
            size=numeral_size,
            cut="fraunces-600-opsz96",
            slot="lead",
            franchise="",
            group=f"franchise:{franchise}:numeral",
            lines=[TextLine(text=f"{entry.episode:02d}", width_px=int(numeral_w * 0.9))]
            if entry.episode is not None
            else [],
            src=(
                entry.banner.url
                if entry.banner is not None
                else (cover.url if cover is not None else None)
            ),
            tracking=-numeral_size * 0.065,
        )
    )
    text = entry.series or ""
    lines = _lines(text, title_w, title_sizes[-1], cut, DISPLAY_TRACKING, limit=2)
    if narrow:
        # r7's phone head is one two-line block over the picture, not two plates.
        primitives.append(
            _text(
                "title",
                text,
                x=title_x,
                y=title_y,
                w=title_w,
                h=title_sizes[0] * len(lines) + 4,
                size=title_sizes[0],
                cut=cut,
                tracking=DISPLAY_TRACKING,
                slot="lead",
                franchise=franchise,
                group=f"franchise:{franchise}:title",
                lines=lines,
            )
        )
    else:
        for index, line in enumerate(lines):
            size = title_sizes[0] if index == 0 else title_sizes[-1]
            primitives.append(
                _text(
                    "title",
                    line.text,
                    x=title_x,
                    y=title_y + (0 if index == 0 else title_sizes[0] + 10),
                    w=min(
                        frame.width_px - title_x - 4,
                        _width(line.text, cut, size, DISPLAY_TRACKING) + 4,
                    ),
                    h=size + 4,
                    size=size,
                    cut=cut,
                    tracking=DISPLAY_TRACKING,
                    slot="lead",
                    franchise=franchise if index == 0 else "",
                    group=f"franchise:{franchise}:title",
                    lines=[TextLine(text=line.text, width_px=line.width_px)],
                )
            )
    title_h = title_sizes[0] * len(lines) + 4 if narrow else title_sizes[0] * len(lines) + 6
    meta_y = title_y + title_h + 8
    primitives.append(
        _text(
            "label",
            _meta(rows),
            x=title_x,
            y=meta_y,
            w=title_w,
            h=15,
            size=11 if not narrow else 9,
            cut="newsreader-400-opsz16",
            franchise="",
            group=f"franchise:{franchise}:meta",
        )
    )
    nested = _nested(rows)
    if nested is not None:
        primitives.append(
            _text(
                "label",
                nested,
                x=title_x,
                y=meta_y + 15,
                w=title_w,
                h=15,
                size=11 if not narrow else 9,
                cut="newsreader-400-opsz16",
                franchise="",
                group=f"franchise:{franchise}:nested",
            )
        )
    # The masthead is last: r7 lays the figure over the paper's name, and the
    # name must still read on top of the picture.
    primitives.append(
        _text(
            "masthead",
            _label(style, PAPER_NAME) or "The Daily Tea",
            x=mast_x,
            y=mast_y,
            w=mast_w,
            h=mast_size + 5,
            size=mast_size,
            cut="fraunces-600-opsz96",
            tracking=MAST_TRACKING,
        )
    )
    primitives.append(
        _text(
            "label",
            _desk(rows, total),
            x=desk_x,
            y=desk_y,
            w=desk_w,
            h=desk_size + 4,
            size=desk_size,
            cut="newsreader-400-opsz16",
            tracking=1.1 if not narrow else 0.5,
            caps=True,
            align="right" if narrow else "left",
            tone="paper",
        )
    )
    return primitives

def _follower(
    frame: Frame,
    direction: FormDirection,
    style: Style,
    route: RouteSelection,
    rows: Sequence[Entry],
    franchise: str,
    *,
    y: int,
    height: int,
    right: bool = False,
) -> list[Primitive]:
    """A follower's own banner is its band; its words stand inside that picture."""
    entry = rows[0]
    narrow = frame.width_px < 500
    primitives: list[Primitive] = []
    banner = entry.banner
    if banner is not None and banner.url:
        primitives.append(
            _picture(
                entry,
                banner,
                x=0,
                y=int(y),
                w=frame.width_px,
                h=max(8, int(height)),
                role="ground",
                slot="follower",
                franchise="",
                group=f"franchise:{franchise}:field",
                fit="cover",
                treatment="scrim",
            )
        )
    else:
        # No banner: a dark ground under the show's own cover, at native width.
        # An empty frame is never the answer (method §3).
        primitives.append(
            Primitive(
                type="picture",
                role="ground",
                x_px=0,
                y_px=int(y),
                w_px=frame.width_px,
                h_px=max(8, int(height)),
                slot="follower",
                picture_scale=stated((None, None), treatment="scrim"),
                lines=[],
                group_id=f"franchise:{franchise}:field",
            )
        )
        cover = entry.picture
        if cover is not None and cover.url and cover.px_w:
            primitives.append(
                _picture(
                    entry,
                    cover,
                    x=0,
                    y=int(y),
                    w=min(frame.width_px, cover.px_w),
                    h=max(8, int(height)),
                    role="ground",
                    slot="follower",
                    franchise="",
                    group=f"franchise:{franchise}:field:art",
                    fit="cover",
                    treatment="plane_art",
                )
            )
    label_w = frame.width_px - 32 if narrow else 330
    label_x = 16 if narrow or not right else frame.width_px - label_w - 30
    label_y = int(y) + (12 if narrow else 14)
    cursor = label_y
    kicker = _kicker(direction, style, rows)
    if kicker is not None:
        primitives.append(
            _text(
                "label",
                kicker,
                x=label_x,
                y=cursor,
                w=label_w,
                h=10,
                size=8,
                cut="newsreader-400-opsz16",
                tracking=1.4,
                caps=True,
                tone="accent",
                group=f"franchise:{franchise}:kicker",
            )
        )
        cursor += 12
    cut = "fraunces-600-opsz44"
    size = max(25, int(route.floor_px.get("title", 25))) if not narrow else 20
    lines = _lines(entry.series or "", label_w, size, cut, DISPLAY_TRACKING, limit=2)
    for index, line in enumerate(lines):
        primitives.append(
            _text(
                "title",
                line.text,
                x=label_x,
                y=cursor,
                w=min(label_w, line.width_px + 4),
                h=size + 4,
                size=size,
                cut=cut,
                tracking=DISPLAY_TRACKING,
                slot="follower",
                franchise=franchise if index == 0 else "",
                group=f"franchise:{franchise}:title",
                lines=[TextLine(text=line.text, width_px=line.width_px)],
            )
        )
        cursor += size + 4
    primitives.append(
        _text(
            "label",
            _meta(rows, studio=True),
            x=label_x,
            y=cursor + 2,
            w=label_w,
            h=13,
            size=10 if not narrow else 9,
            cut="newsreader-400-opsz16",
            tone="paper",
            group=f"franchise:{franchise}:meta",
        )
    )
    native = _native(rows)
    if native is not None:
        primitives.append(
            _text(
                "label",
                native,
                x=label_x,
                y=cursor + 16,
                w=label_w,
                h=11,
                size=9 if not narrow else 8,
                cut="newsreader-400-opsz16",
                tone="paper",
                group=f"franchise:{franchise}:native",
            )
        )
    return primitives

def _wall(
    frame: Frame,
    groups: Sequence[tuple[str, list[Entry]]],
    *,
    style: Style,
) -> list[Primitive]:
    """A gallery wall: covers touch, each label stands on its own picture."""
    margin = frame.margin_left_px
    narrow = frame.width_px < 500
    cols = 1 if narrow else 2
    gap = 8
    cell_w = (frame.width_px - 2 * margin - gap * (cols - 1)) // cols
    rows = max(1, (len(groups) + cols - 1) // cols)
    cell_h = max(120, (frame.height_px - frame.folio_bottom_px - 120) // rows - 8)
    primitives: list[Primitive] = [
        Primitive(
            type="rule",
            role="rule",
            x_px=0,
            y_px=0,
            w_px=frame.width_px,
            h_px=6,
            tone="stock",
            lines=[],
            hard_edge=True,
            group_id="wall:edge",
        )
    ]
    for index, (franchise, rows) in enumerate(groups):
        entry = rows[0]
        column, row = index % cols, index // cols
        x = margin + column * (cell_w + gap)
        base = 4 if len(groups) > 1 else frame.height_px - frame.folio_bottom_px - cell_h - 110
        y = base + row * (cell_h + gap + 24)
        picture = entry.picture
        label_y = y + cell_h + 2
        if picture is not None and picture.url and not picture.missing:
            w = min(cell_w, picture.px_w or cell_w)
            h = min(cell_h, round(w * (picture.px_h or cell_h) / (picture.px_w or w)))
            label_y = y + h + 2
            primitives.append(
                _picture(
                    entry,
                    picture,
                    x=x,
                    y=y,
                    w=w,
                    h=h,
                    role="picture",
                    slot="index",
                    franchise="",
                    group=f"wall:{franchise}",
                )
            )
        primitives.append(
            _text(
                "title",
                entry.series or "",
                x=x,
                y=label_y,
                w=cell_w,
                h=22,
                size=9,
                cut="fraunces-600-opsz44",
                slot="index",
                franchise=franchise,
                group=f"wall:{franchise}:label",
                lines=_lines(
                    entry.series or "", cell_w, 9, "fraunces-600-opsz44",
                    DISPLAY_TRACKING, limit=2,
                ),
            )
        )
    return primitives
