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
from app.curated.contracts.picture_facts import of
from app.curated.contracts.picture_scale import stated
from app.curated.contracts.style import Frame, Style

from .form_method import ground_of
from .form_primitives import (
    DISPLAY_TRACKING,
    MAST_TRACKING,
    PAPER_NAME,
    _desk,
    _floors,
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


def _monument_text(entry: Entry, route: RouteSelection) -> str:
    """The route names the monument facet; the row may not have an episode."""
    for binding in route.slots:
        if binding.slot != "monument" or binding.facet is None:
            continue
        for measure in entry.measures:
            if measure.code == binding.facet:
                return f"{int(measure.value)}"
    return f"{entry.episode:02d}" if entry.episode is not None else ""


def _fit_title(text: str, width: int, sizes: tuple[int, ...], cut: str) -> tuple[int, ...]:
    """Let a long title keep its words by stepping the style's ladder down, never clipping."""
    trial = list(sizes)
    while True:
        lines = _lines(text, width, trial[-1], cut, DISPLAY_TRACKING, limit=2)
        if not lines or all(line.width_px <= width - 8 for line in lines):
            return tuple(trial)
        if trial[0] <= 24:
            return tuple(trial)
        trial = [max(24, size - 2) for size in trial]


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
        title_x, title_y = 496, 190
        title_w = frame.width_px - title_x - 12
        title_sizes = (floors.get("title_a4", 42), floors.get("title_a4_second", 38))
        numeral_x, numeral_y = 350, 360
        numeral_w, numeral_h = 400, floors.get("numeral", 326)
        numeral_size = floors.get("numeral_size", 300)
        poster_x, poster_y, poster_limit = 20, -92, 460
    cut = "fraunces-600-opsz44"
    title_sizes = _fit_title(entry.series or "", title_w, title_sizes, cut)
    primitives: list[Primitive] = []
    ground = ground_of(entry)
    if ground.picture is not None:
        primitives.append(
            _picture(
                entry,
                ground.picture,
                x=0,
                y=0,
                w=frame.width_px,
                h=height,
                role="ground",
                slot="lead",
                franchise="",
                group="sky",
                fit="cover",
                treatment="scrim",
            )
        )
    else:
        # No wide sharp art: the page still opens on the show's own colour field.
        primitives.append(
            Primitive(
                type="rule",
                role="ground",
                x_px=0,
                y_px=0,
                w_px=frame.width_px,
                h_px=height,
                tone="stock",
                lines=[],
                group_id="sky:colour_field",
            )
        )
    cover = entry.picture
    cover_capacity = of(cover).capacity if cover is not None else None
    native_w = cover_capacity.px_w if cover_capacity is not None else None
    native_h = cover_capacity.px_h if cover_capacity is not None else None
    if (
        cover is not None
        and cover.url
        and cover.facts.affordance.refusal != "missing_file"
        and native_w is not None
    ):
        poster_w = min(native_w, poster_limit)
        poster_h = round(poster_w * (native_h or poster_w) / native_w)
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
    numeral = _text(
        "numeral",
        _monument_text(entry, route),
        x=numeral_x,
        y=numeral_y,
        w=numeral_w,
        h=numeral_h,
        size=numeral_size,
        cut="fraunces-600-opsz96",
        slot="lead",
        franchise="",
        group=f"franchise:{franchise}:numeral",
        lines=[TextLine(text=_monument_text(entry, route), width_px=int(numeral_w * 0.9))]
        if _monument_text(entry, route)
        else [],
        src=(
            entry.banner.url
            if entry.banner is not None
            else (cover.url if cover is not None else None)
        ),
        tracking=-numeral_size * 0.065,
    )
    primitives.append(numeral.model_copy(update={"hard_edge": True}))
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
            _desk(rows, total, route=route, style=style),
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
        cover_capacity = of(cover).capacity if cover is not None else None
        native_w = cover_capacity.px_w if cover_capacity is not None else None
        if cover is not None and cover.url and native_w is not None:
            primitives.append(
                _picture(
                    entry,
                    cover,
                    x=0,
                    y=int(y),
                    w=min(frame.width_px, native_w),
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
    route: RouteSelection | None = None,
) -> list[Primitive]:
    """A gallery wall: fewer, larger covers, with a banner dissolving into the foot.

    The number of covers and the shape of the field come from this sheet's material, not
    from a fixed grid. Every cover keeps its native aspect; none is padded or repeated.
    """
    narrow = frame.width_px < 500
    primitives: list[Primitive] = [
        _text(
            "masthead",
            _label(style, PAPER_NAME) or "The Daily Tea",
            x=16 if narrow else 38,
            y=10 if narrow else 16,
            w=170 if narrow else 340,
            h=27 if narrow else 48,
            size=23 if narrow else 43,
            cut="fraunces-600-opsz96",
            tracking=MAST_TRACKING,
        ),
        _text(
            "label",
            _desk(
                [entry for _, rows in groups for entry in rows],
                len(groups),
                route=route,
                style=style,
            ),
            x=196 if narrow else frame.width_px - 300,
            y=13 if narrow else 22,
            w=178 if narrow else 260,
            h=14,
            size=8 if narrow else 9,
            cut="newsreader-400-opsz16",
            tracking=0.5 if narrow else 1.1,
            caps=True,
            align="right" if narrow else "left",
            tone="paper",
        ),
    ]

    # One field at the foot, taken from a real banner when this day has one. It is the
    # sheet's quiet chord, not a filler band, and it feathers into the folio.
    field_entry = groups[0][1][0]
    field = ground_of(field_entry)
    foot_y = 760 if not narrow else 560
    foot_h = max(120, frame.height_px - frame.folio_bottom_px - foot_y - 56)
    if field.picture is not None:
        primitives.append(
            _picture(
                field_entry,
                field.picture,
                x=0,
                y=foot_y,
                w=frame.width_px,
                h=foot_h,
                role="ground",
                slot="follower",
                franchise="",
                group="wall:field",
                fit="cover",
                treatment="scrim",
            )
        )

    def cover(index: int, entry: Entry, x: int, y: int, w: int, h: int, size: int) -> None:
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
                group=f"wall:{entry.series_id}",
            )
            primitives.append(
                placed.model_copy(update={"hard_edge": index == 0}) if index == 0 else placed
            )
            label_y = y + drawn_h - label_h - 4
        else:
            label_y = y + h - label_h - 4
        primitives.append(
            _text(
                "title",
                entry.series or "",
                x=x,
                y=max(y, label_y),
                w=w,
                h=label_h,
                size=size,
                cut="fraunces-600-opsz44",
                slot="index",
                franchise=entry.series_id,
                group=f"wall:{entry.series_id}:label",
                lines=_lines(
                    entry.series or "",
                    w,
                    size,
                    "fraunces-600-opsz44",
                    DISPLAY_TRACKING,
                    limit=2,
                ),
            )
        )

    entries = [(key, rows[0]) for key, rows in groups]
    if narrow:
        gap, left = 8, 8
        cell_w = (frame.width_px - 2 * left - gap) // 2
        for index, (_, entry) in enumerate(entries):
            x = left + (index % 2) * (cell_w + gap)
            y = 84 + (index // 2) * 310
            cover(index, entry, x, y, cell_w, 292, 10)
        return primitives

    if len(entries) <= 2:
        cover(0, entries[0][1], 20, 96, 460, 652, 19)
        if len(entries) == 2:
            cover(1, entries[1][1], 496, 96, 278, 420, 13)
        return primitives
    if len(entries) == 3:
        cover(0, entries[0][1], 20, 96, 460, 652, 19)
        cover(1, entries[1][1], 496, 96, 278, 322, 11)
        cover(2, entries[2][1], 496, 432, 278, 320, 11)
        return primitives
    gap, left = 8, 20
    cell_w = (frame.width_px - 2 * left - gap) // 2
    cell_h = 300
    for index, (_, entry) in enumerate(entries):
        x = left + (index % 2) * (cell_w + gap)
        y = 96 + (index // 2) * (cell_h + gap)
        cover(index, entry, x, y, cell_w, cell_h, 12)
    return primitives
