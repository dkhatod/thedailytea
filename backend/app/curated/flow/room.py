"""A followed topic as a room (DK0554, ADR-0121): the page negotiates with its stories.

The stories offer a headline, a summary, the outlets that filed each and a date. The room asks
what fits. One lead breadth picks a **tier** (a quiet night sets its headline huge, a busy night
lists more), the blocks are measured on the font's own advances, and a block that cannot fit is
dropped with a `{kind, code, params}` reason, never silently. Everything a designer would tune
(the tiers, the type rows, the gauge's tick, the ground, the axis) is the desk row's
`RoomSpec`; nothing here names a desk or a topic.

The hierarchy is the design: the headline leads; breadth ranks the rows and picks the tier but
prints small (one tick per newsroom), and the outlets' names are a footnote.
"""

from __future__ import annotations

from collections.abc import Mapping, Sequence
from dataclasses import dataclass, field
from datetime import datetime
from math import sqrt

from app.curated.contracts.common import JsonScalar, Reason
from app.curated.contracts.desk_records import RoomSpec, RoomTier
from app.curated.contracts.facts import ItemFacts
from app.curated.contracts.form_route import resolve_fact
from app.curated.contracts.page_draw import ShapeGeometry
from app.curated.contracts.page_plan import Palette, Primitive
from app.curated.contracts.style import Frame, Style

from .form_primitives import _lines, _text, _width
from .room_photo import photo_ground
from .screen_furniture import cut_of, size_of

#: How many rows' worth of "+ N more" the room keeps room for under its last row.
_MORE_PX = 30


@dataclass(frozen=True)
class Room:
    """What one room measured and drew: its primitives, the stories it seated and its reasons."""

    primitives: list[Primitive]
    placed: list[str] = field(default_factory=list)
    left: list[str] = field(default_factory=list)
    reasons: list[Reason] = field(default_factory=list)
    height_px: int = 0


def weight_of(item: ItemFacts, path: str) -> int:
    """The number a room ranks one story by; a story that states none weighs nothing."""
    value = resolve_fact(path, [item], ())
    return int(value) if isinstance(value, int | float) else 0


def tier_of(spec: RoomSpec, weight: int) -> RoomTier:
    """The widest tier the lead's weight reaches: tiers run widest first, the last states 0."""
    return next(one for one in spec.tiers if weight >= one.min_weight)


def _row(style: Style, name: str, fallback: str) -> tuple[float, int, str]:
    """A type row's size, line and cut: the designer's row, never a number in code."""
    row = style.types.get(name) or style.types[fallback]
    size = float(size_of(style, name, fallback=fallback) or 14)
    line = int(getattr(row, "line_px", None) or round(size * 1.2))
    return size, line, cut_of(style, name, fallback=fallback)


def _day(item: ItemFacts) -> str:
    when = item.when.at if item.when is not None else None
    return f"{when.day} {when:%b}".upper() if isinstance(when, datetime) else ""


def _restates(item: ItemFacts) -> bool:
    """Whether a summary only repeats its headline (GAP-47): it prints once, not twice."""
    brief = (item.brief or "").casefold().strip()
    return not brief or brief.startswith(item.title.casefold()[:40])


def _bars(count: int, *, tick: int, gap: int, high: int, tone: str = "accent") -> tuple:
    """One mark per unit: a thin bar each, left to right (the gauge and a row's strip)."""
    return tuple(
        ShapeGeometry(
            kind="path",
            d=f"M{i * (tick + gap)} 0 H{i * (tick + gap) + tick} V{high} H{i * (tick + gap)} Z",
            fill=tone,  # type: ignore[arg-type]
        )
        for i in range(count)
    )


def _shape(marks: tuple, *, x: int, y: int, w: int, h: int, group: str) -> Primitive:
    return Primitive(
        type="shape",
        role="marks",
        x_px=x,
        y_px=y,
        w_px=max(1, w),
        h_px=max(1, h),
        shape=marks,
        group_id=group,
    )


def room(
    style: Style,
    facts: Mapping[str, ItemFacts],
    ids: Sequence[str],
    *,
    box: tuple[int, int, int, int],
    spec: RoomSpec,
    frame: Frame,
    topic: str,
    desk_id: str = "",
    seated: Sequence[str] = (),
    palette: Palette | None = None,
) -> Room:
    """The room: stories ranked by the spec's weight, at the tier the lead's breadth earns.

    A `ledger` spec is the same sheet read closely (DK0554 M1): it takes the stories the
    desk's earlier pages did not seat (`seated`), ranks on from where they stopped, and sets
    its rows at the largest tier whose whole list fits the page.
    """
    items = [facts[one] for one in ids if one in facts]
    reasons: list[Reason] = []
    if not items:
        return Room(primitives=[], reasons=reasons)
    items.sort(key=lambda one: -weight_of(one, spec.weight))
    if spec.mode == "ledger":
        return _ledger(
            style, spec, [one for one in items if one.item_id not in set(seated)],
            first=len(set(seated)) + 1, box=box, topic=topic,
        )  # fmt: skip
    lead, rest = items[0], items[1:]
    tier = tier_of(spec, weight_of(lead, spec.weight))
    reasons.append(
        Reason(
            kind="layout",
            code="room.tier",
            params={
                "tier": tier.name,
                "lead_weight": weight_of(lead, spec.weight),
                "knob": "tiers",
            },
        )
    )
    x0, top, w, h = box
    out: list[Primitive] = []

    label_size, _, label_cut = _row(style, spec.label_type, "label")
    y = 0
    y += _head(out, style, spec, items, topic, x0=x0, w=w, y=y)
    y += spec.gap_px
    y += _lead(out, style, spec, tier, lead, x0=x0, w=w, y=y, reasons=reasons)
    y += spec.gap_px

    # What the lead leaves is the room's to spend, highest priority first: the rows (at least
    # `min_rows`), then the dated axis. A block that cannot fit is dropped and says why.
    room_px = h - y
    axis_px = spec.axis_px + spec.gap_px
    row_cost = [_row_height(style, spec, tier, one, w) for one in rest]
    floor = sum(row_cost[: spec.min_rows]) + (_MORE_PX if len(rest) > spec.min_rows else 0)
    use_axis = spec.axis and len(items) >= spec.axis_min_items
    if use_axis and room_px - axis_px < floor:
        use_axis = False
        reasons.append(
            Reason(
                kind="layout",
                code="room.block_dropped",
                params={"block": "axis", "why": "no_room", "knob": "axis_px"},
            )
        )
    rows_room = room_px - (axis_px if use_axis else 0)
    shown, used = [], 0
    for one, cost in zip(rest, row_cost, strict=True):
        more = len(rest) - len(shown) - 1
        if used + cost + (_MORE_PX if more > 0 else 0) > rows_room:
            break
        shown.append(one)
        used += cost
    left = rest[len(shown) :]
    y += _rows(out, style, spec, tier, shown, x0=x0, w=w, y=y, costs=row_cost)
    if left:
        out.append(
            _text(
                "label",
                (style.labels.get("room.more", "+ {n} more").format(n=len(left))),
                x=x0,
                y=y + 9,
                w=w,
                h=int(label_size) + 4,
                size=label_size,
                cut=label_cut,
                tone="soft",
                caps=True,
                tracking=1.6,
            )
        )
        y += _MORE_PX
        reasons.append(
            Reason(
                kind="layout",
                code="room.rows_cut",
                params={"printed": len(shown), "more": len(left), "knob": "min_rows"},
            )
        )
    if use_axis:
        _axis(out, style, spec, items, x0=x0, w=w, y=h - spec.axis_px)
    # The ground is set last, where the blocks leave it the most air (GAP-58): the word's
    # three candidate bands are measured against every text box and the least covered wins.
    photo, photo_reason = photo_ground(spec, items, palette, frame, out)
    ground, ground_params = (
        (None, {}) if photo else _ground(style, spec, topic, out, x0=x0, w=w, h=h)
    )
    if photo and photo_reason is not None:
        reasons.append(photo_reason)
    elif ground_params:
        if ground is not None:
            out.insert(0, ground)
        # One reason states the ground: the word, where it sits, and why no photograph took it.
        key = "why" if ground is not None else "photo"
        why = {key: photo_reason.params["why"]} if photo_reason is not None else {}
        reasons.append(Reason(kind="layout", code="room.ground", params={**ground_params, **why}))
    if top:
        out = [one.model_copy(update={"y_px": one.y_px + top}) for one in out]
    if photo:
        out = [*photo, *out]
    return Room(
        primitives=out,
        placed=[lead.item_id, *[one.item_id for one in shown]],
        left=[one.item_id for one in left],
        reasons=reasons,
        height_px=h,
    )


#: The same for Fraunces' lining figures, which stand taller than the capitals' ink box
#: (measured on the 14 monument, 6 December: ink at 0.14 to 0.85 of the box).
_DIGIT_TOP, _DIGIT_BOTTOM = 0.14, 0.85

#: The share of a caps line's box its ink covers, top and bottom (Fraunces capitals).
_INK_TOP, _INK_BOTTOM = 0.2, 0.92


def _ground(
    style: Style,
    spec: RoomSpec,
    topic: str,
    placed: Sequence[Primitive],
    *,
    x0: int,
    w: int,
    h: int,
) -> tuple[Primitive | None, dict[str, JsonScalar]]:
    """The topic's word set across the sheet, faint, in the band the text covers least.

    The word starts as wide as the sheet; its three candidate bands (head, middle, foot) are
    scored by the share of the word's ink box that real text boxes cover, and the least covered
    wins (the foot on a tie: a printer's folio). When even that band is covered above
    `ground_max_cover`, the word steps down (`ground_steps`) and looks again; no size finds a
    clear band, no word is printed. Returns the primitive and the reason's params (GAP-67).
    """
    if spec.ground == "none" or not topic:
        return None, {"ground": "none", "why": "off"}
    cut = cut_of(style, spec.ground_type, fallback="label")
    word = topic.upper()
    unit = max(1, _width(word, cut, 100))
    full = min(w * 1.0 / unit * 100, h * 0.5)
    texts = [one for one in placed if one.type == "text"]
    best: tuple[float, str, float, float] | None = None
    for step in spec.ground_steps:
        size = full * step
        ink_h = size * (_INK_BOTTOM - _INK_TOP)

        def covered(y: float, size: float = size, ink_h: float = ink_h) -> float:
            top, bottom = y + size * _INK_TOP, y + size * _INK_BOTTOM
            area = 0.0
            for one in texts:
                dy = min(bottom, one.y_px + one.h_px) - max(top, one.y_px)
                dx = min(x0 + w, one.x_px + one.w_px) - max(x0, one.x_px)
                if dy > 0 and dx > 0:
                    area += dy * dx
            return area / (ink_h * w)

        bands = {
            "foot": h - size * _INK_BOTTOM,
            "middle": (h - size) * 0.5,
            "head": 0.0,
        }
        name = min(bands, key=lambda key: covered(bands[key]))
        share = covered(bands[name])
        best = (size, name, share, bands[name])
        if share <= spec.ground_max_cover:
            break
    if best is None:
        return None, {"ground": "none", "why": "off"}
    size, name, share, y = best
    params: dict[str, JsonScalar] = {
        "word": topic,
        "band": name,
        "covered": round(share, 3),
        "scale": round(size / full, 2),
        "knob": "ground_max_cover",
    }
    if share > spec.ground_max_cover:
        return None, {"ground": "none", "why": "covered", **params}
    return (
        Primitive(
            type="text",
            role="label",
            x_px=x0,
            y_px=int(y),
            w_px=w,
            h_px=int(size),
            cut=cut,
            size_px=size,
            line_px=int(size),
            lines=[_line(word, min(w, int(unit * size / 100)))],
            tone="chalk",
            opacity=spec.ground_opacity,
            group_id="room:ground",
        ),
        {"ground": "word", **params},
    )


def _counted(style: Style, key: str, n: int, fallback: str) -> str:
    """A count in words: `<key>.one` states the singular, `<key>` the plural (a label, not code)."""
    word = style.labels.get(f"{key}.one") if n == 1 else None
    return (word or style.labels.get(key, fallback)).format(n=n)


def _line(text: str, width: int):
    from app.curated.contracts.page_plan import TextLine

    return TextLine(text=text, width_px=width)


def _head(
    out: list[Primitive],
    style: Style,
    spec: RoomSpec,
    items: Sequence[ItemFacts],
    topic: str,
    *,
    x0: int,
    w: int,
    y: int,
    counts: str = "",
) -> int:
    size, _, cut = _row(style, spec.head_type, "label")
    stories, reports = len(items), sum(weight_of(one, spec.weight) for one in items)
    counts = counts or style.labels.get("room.head", "{stories} · {reports}").format(
        stories=_counted(style, "room.stories", stories, "{n} stories"),
        reports=_counted(style, "room.reports", reports, "{n} reports"),
    )
    width = _width(counts.upper(), cut, size, 1.6)
    for text, x, align in ((topic, x0, "left"), (counts, x0 + w - width, "right")):
        out.append(
            _text(
                "label",
                text,
                x=x,
                y=y,
                w=w if align == "left" else width + 2,
                h=int(size) + 4,
                size=size,
                cut=cut,
                tone="chalk" if align == "left" else "soft",
                caps=True,
                tracking=1.6,
                align=align,
            )
        )
    out.append(
        Primitive(
            type="rule",
            role="rule",
            x_px=x0,
            y_px=y + int(size) + 10,
            w_px=w,
            h_px=1,
            tone="hair",
            group_id="room:head",
        )
    )
    return int(size) + 11


def _lead(
    out: list[Primitive],
    style: Style,
    spec: RoomSpec,
    tier: RoomTier,
    lead: ItemFacts,
    *,
    x0: int,
    w: int,
    y: int,
    reasons: list[Reason],
) -> int:
    """The headline, its summary, and the small gauge: one tick for every newsroom that filed."""
    top = y
    k_size, _, k_cut = _row(style, spec.label_type, "label")
    kicker = style.labels.get("room.kicker", "Lead · published {day}").format(day=_day(lead))
    out.append(
        _text(
            "label", kicker, x=x0, y=y, w=w, h=int(k_size) + 4, size=k_size, cut=k_cut,
            tone="accent", caps=True, tracking=1.6,
        )
    )  # fmt: skip
    y += int(k_size) + 12
    outlets = lead.coverage.outlets if lead.coverage else ()
    monument = False
    if tier.numeral_type and len(outlets) >= 2:
        spent, arranged = _monument(out, style, spec, tier.numeral_type, outlets, x0=x0, w=w, y=y)
        monument = spent > 0
        y += spent
        if monument:
            reasons.append(
                Reason(
                    kind="layout",
                    code="room.monument",
                    params={
                        "arrangement": arranged,
                        "ticks": len(outlets),
                        "knob": "monument_arrangements",
                    },
                )
            )
        else:
            reasons.append(
                Reason(
                    kind="layout",
                    code="room.block_dropped",
                    params={"block": "monument", "why": "no_room", "knob": "monument_min_pitch_px"},
                )
            )
    h_size, h_line, h_cut = _row(style, tier.headline_type, "title")
    lines = _lines(lead.title, w, int(h_size), h_cut, limit=8)
    headline = _text(
        "title", lead.title, x=x0, y=y, w=w, h=h_line * len(lines), size=h_size, cut=h_cut,
        tone="chalk", lines=lines, slot="lead",
    )  # fmt: skip
    out.append(headline.model_copy(update={"item_id": lead.item_id}))
    y += h_line * len(lines) + 14
    if _restates(lead):
        reasons.append(
            Reason(kind="layout", code="room.summary_dropped", params={"why": "restates_title"})
        )
    else:
        s_size, s_line, s_cut = _row(style, spec.summary_type, "row-summary")
        sm = _lines((lead.brief or ""), int(w * 0.8), int(s_size), s_cut, limit=3, ellipsis=True)
        out.append(
            _text(
                "deck", lead.brief or "", x=x0, y=y, w=int(w * 0.8), h=s_line * len(sm),
                size=s_size, cut=s_cut, tone="soft", lines=sm,
            )
        )  # fmt: skip
        y += s_line * len(sm) + 14
    if outlets:
        if not monument:
            n = len(outlets)
            pitch = spec.tick_px + spec.tick_gap_px
            out.append(
                _shape(
                    _bars(n, tick=spec.tick_px, gap=spec.tick_gap_px, high=spec.gauge_px),
                    x=x0, y=y, w=n * pitch, h=spec.gauge_px, group="room:gauge",
                )
            )  # fmt: skip
            said = style.labels.get("room.reported", "reported by {n}").format(n=n)
            out.append(
                _text(
                    "label", said, x=x0 + n * pitch + 12, y=y + 5, w=w - n * pitch - 12,
                    h=int(k_size) + 4, size=k_size, cut=k_cut, tone="soft", caps=True,
                    tracking=1.6,
                )
            )  # fmt: skip
            y += spec.gauge_px + 10
        m_size, m_line, m_cut = _row(style, spec.meta_type, "row-meta")
        names = _lines(
            " · ".join(outlets), int(w * 0.9), int(m_size), m_cut, limit=2, ellipsis=True
        )
        out.append(
            _text(
                "note", " · ".join(outlets), x=x0, y=y, w=int(w * 0.9), h=m_line * len(names),
                size=m_size, cut=m_cut, tone="soft", lines=names,
            )
        )  # fmt: skip
        y += m_line * len(names)
    return y - top


def _monument(
    out: list[Primitive],
    style: Style,
    spec: RoomSpec,
    numeral_type: str,
    outlets: Sequence[str],
    *,
    x0: int,
    w: int,
    y: int,
) -> tuple[int, str]:
    """The breadth as the page's poster: the count at display scale, one tall tick per newsroom.

    The ticks stand beside the numeral and as tall as its ink, so the number can be checked by
    counting. When the numeral leaves the ticks less than `monument_min_pitch_px` each, nothing
    is drawn and (0, "") is returned (the caller states why). Returns the height spent and the
    arrangement that fit (`beside`, or `stacked` when the frame is too narrow for it).
    """
    size, _, cut = _row(style, numeral_type, "title")
    n, text = len(outlets), str(len(outlets))
    numeral_w = _width(text, cut, size)
    ink_top, ink_bottom = round(_DIGIT_TOP * size), round(_DIGIT_BOTTOM * size)
    high = ink_bottom - ink_top
    for arrangement in spec.monument_arrangements:
        beside = arrangement == "beside"
        room_w = w - numeral_w - spec.monument_gap_px if beside else w
        pitch = room_w // n
        if pitch < spec.monument_min_pitch_px:
            continue
        pitch = min(pitch, spec.monument_max_pitch_px)
        tick = max(1, round(pitch * spec.monument_bar_share))
        out.append(
            _text(
                "title", text, x=x0, y=max(0, y - ink_top), w=numeral_w, h=ink_bottom,
                size=size, cut=cut, tone="accent", group="room:numeral",
            )
        )  # fmt: skip
        tick_x = x0 + numeral_w + spec.monument_gap_px if beside else x0
        tick_y = y if beside else y + high + spec.monument_gap_px // 2
        tick_h = high if beside else spec.monument_stack_px
        out.append(
            _shape(
                _bars(n, tick=tick, gap=pitch - tick, high=tick_h),
                x=tick_x, y=tick_y, w=n * pitch - (pitch - tick), h=tick_h, group="room:gauge",
            )
        )  # fmt: skip
        spent = (tick_y - y) + tick_h if not beside else high
        return spent + 18, arrangement
    return 0, ""


def _row_height(style: Style, spec: RoomSpec, tier: RoomTier, item: ItemFacts, w: int) -> int:
    pad = 12
    t_size, t_line, t_cut = _row(style, tier.row_type, "row-title")
    gutter = 52
    strip = 14 * (spec.tick_px + spec.tick_gap_px) + 24
    title = _lines(item.title, w - gutter - strip, int(t_size), t_cut, limit=8)
    h = pad * 2 + t_line * len(title)
    if tier.row_summary and not _restates(item):
        s_size, s_line, s_cut = _row(style, spec.summary_type, "row-summary")
        h += 8 + s_line * len(
            _lines(item.brief or "", w - gutter - strip, int(s_size), s_cut, limit=2, ellipsis=True)
        )
    if tier.row_meta:
        h += 20
    return h


def _rows(
    out: list[Primitive],
    style: Style,
    spec: RoomSpec,
    tier: RoomTier,
    shown: Sequence[ItemFacts],
    *,
    x0: int,
    w: int,
    y: int,
    costs: Sequence[int],
    first: int = 2,
) -> int:
    pad, gutter = 12, 52
    strip = 14 * (spec.tick_px + spec.tick_gap_px) + 24
    t_size, t_line, t_cut = _row(style, tier.row_type, "row-title")
    l_size, _, l_cut = _row(style, spec.label_type, "label")
    cursor = y
    for rank, item in enumerate(shown, start=first):
        cost = costs[rank - first]
        out.append(
            Primitive(
                type="rule", role="rule", x_px=x0, y_px=cursor, w_px=w, h_px=1, tone="hair",
                group_id="room:rule",
            )
        )  # fmt: skip
        out.append(
            _text(
                "label", f"{rank:02d}", x=x0, y=cursor + pad + 3, w=gutter - 8, h=int(l_size) + 4,
                size=l_size, cut=l_cut, tone="soft", caps=True, tracking=1.6,
            )
        )  # fmt: skip
        title = _lines(item.title, w - gutter - strip, int(t_size), t_cut, limit=8)
        text_y = cursor + pad
        heading = _text(
            "heading", item.title, x=x0 + gutter, y=text_y, w=w - gutter - strip,
            h=t_line * len(title), size=t_size, cut=t_cut, tone="chalk", lines=title,
        )  # fmt: skip
        out.append(heading.model_copy(update={"item_id": item.item_id}))
        text_y += t_line * len(title)
        if tier.row_summary and not _restates(item):
            s_size, s_line, s_cut = _row(style, spec.summary_type, "row-summary")
            sm = _lines(
                item.brief or "", w - gutter - strip, int(s_size), s_cut, limit=2, ellipsis=True
            )
            out.append(
                _text(
                    "deck", item.brief or "", x=x0 + gutter, y=text_y + 8, w=w - gutter - strip,
                    h=s_line * len(sm), size=s_size, cut=s_cut, tone="soft", lines=sm,
                )
            )  # fmt: skip
        outlets = item.coverage.outlets if item.coverage else ()
        if tier.row_meta and outlets:
            # The room reserved this line (`_row_height`): it names who filed, small.
            m_size, m_line, m_cut = _row(style, spec.meta_type, "row-meta")
            meta_y = cursor + cost - pad - m_line
            names = _lines(
                " · ".join(outlets), w - gutter - strip, int(m_size), m_cut, limit=1, ellipsis=True
            )
            out.append(
                _text(
                    "note", " · ".join(outlets), x=x0 + gutter, y=meta_y, w=w - gutter - strip,
                    h=m_line, size=m_size, cut=m_cut, tone="soft", lines=names,
                )
            )  # fmt: skip
        n = weight_of(item, spec.weight)
        pitch = spec.tick_px + spec.tick_gap_px
        out.append(
            _shape(
                _bars(n, tick=spec.tick_px, gap=spec.tick_gap_px, high=spec.gauge_px - 4),
                x=x0 + w - n * pitch, y=cursor + pad + 4, w=n * pitch, h=spec.gauge_px - 4,
                group="room:strip",
            )
        )  # fmt: skip
        cursor += cost
    return cursor - y


def _axis(
    out: list[Primitive],
    style: Style,
    spec: RoomSpec,
    items: Sequence[ItemFacts],
    *,
    x0: int,
    w: int,
    y: int,
) -> None:
    """The dated axis: each story a dot on the day it was published, larger as more filed it."""
    dated = [(one, one.when.at) for one in items if one.when is not None]
    if len(dated) < 2:
        return
    l_size, _, l_cut = _row(style, spec.label_type, "label")
    first = min(at for _, at in dated)
    last = max(at for _, at in dated)
    span = max((last - first).total_seconds(), 86400.0)
    base = 40
    marks: list[ShapeGeometry] = [
        ShapeGeometry(kind="path", d=f"M0 {base} H{w} V{base + 1} H0 Z", fill="hair")
    ]
    pad = 14
    for one, at in dated:
        cx = pad + (at - first).total_seconds() / span * (w - 2 * pad)
        r = max(3.0, sqrt(weight_of(one, spec.weight)) * 3.2)
        marks.append(ShapeGeometry(kind="circle", cx=cx, cy=base, r=r, fill="accent", opacity=0.85))
        if one is items[0]:
            marks.append(
                ShapeGeometry(
                    kind="circle", cx=cx, cy=base, r=r + 4, stroke="accent", stroke_px=1.0
                )
            )
    out.append(_shape(tuple(marks), x=x0, y=y, w=w, h=base + 14, group="room:axis"))
    title = style.labels.get("room.axis", "When published")
    out.append(
        _text(
            "label", title, x=x0, y=y, w=w // 2, h=int(l_size) + 4, size=l_size, cut=l_cut,
            tone="soft", caps=True, tracking=1.6,
        )
    )  # fmt: skip
    ends = f"{first.day} {first:%b} - {last.day} {last:%b}".upper()
    width = _width(ends, l_cut, l_size, 1.6)
    out.append(
        _text(
            "label", ends, x=x0 + w - width, y=y, w=width + 2, h=int(l_size) + 4, size=l_size,
            cut=l_cut, tone="soft", caps=True, tracking=1.6, align="right",
        )
    )  # fmt: skip
    # The three heaviest stories name their day; a label that would land on another, or past the
    # sheet's edge, is moved inside it, and one that still collides is not printed (two stories
    # on one day state it once).
    taken: list[tuple[int, int]] = []
    heavy = sorted(dated, key=lambda p: -weight_of(p[0], spec.weight))[:3]
    for one, at in heavy:
        cx = x0 + pad + (at - first).total_seconds() / span * (w - 2 * pad)
        text = _day(one)
        tw = _width(text, l_cut, l_size, 1.6)
        left = int(min(max(cx - tw / 2, x0), x0 + w - tw - 2))
        if any(left < end + 8 and left + tw + 2 > start - 8 for start, end in taken):
            continue
        taken.append((left, left + tw + 2))
        out.append(
            _text(
                "label", text, x=left, y=y + base + 20, w=tw + 2,
                h=int(l_size) + 4, size=l_size, cut=l_cut, tone="soft", caps=True, tracking=1.6,
            )
        )  # fmt: skip


def _ledger(
    style: Style,
    spec: RoomSpec,
    items: Sequence[ItemFacts],
    *,
    first: int,
    box: tuple[int, int, int, int],
    topic: str,
) -> Room:
    """The room's books: the stories it had no room for, ranked on, on the paper's daylight.

    The negotiation is the sheet's own: tiers run largest type first, and the first whose whole
    list fits prints; none fitting prints the smallest and states what it left. The page states
    its ink (`room.ledger`), so the ground follows the page and no engine line names a desk.
    """
    x0, top, w, h = box
    if not items:
        return Room(primitives=[], reasons=[])
    out: list[Primitive] = []
    count = _counted(style, "room.ledger.head", len(items), "{n} more stories")
    y = _head(out, style, spec, items, topic, x0=x0, w=w, y=0, counts=count) + spec.gap_px
    room_px = h - y
    chosen, costs = spec.tiers[-1], []
    for tier in spec.tiers:
        costs = [_row_height(style, spec, tier, one, w) for one in items]
        chosen = tier
        if sum(costs) <= room_px:
            break
    shown, used = [], 0
    for one, cost in zip(items, costs, strict=True):
        more = len(items) - len(shown) - 1
        if used + cost + (_MORE_PX if more > 0 else 0) > room_px:
            break
        shown.append(one)
        used += cost
    left = items[len(shown) :]
    reasons = [
        Reason(
            kind="layout",
            code="room.ledger",
            params={
                "ink": spec.ink,
                "tier": chosen.name,
                "rows": len(shown),
                "fill": round((y + used) / h, 2),
                "knob": "tiers",
            },
        )
    ]
    y += _rows(out, style, spec, chosen, shown, x0=x0, w=w, y=y, costs=costs, first=first)
    if left:
        l_size, _, l_cut = _row(style, spec.label_type, "label")
        out.append(
            _text(
                "label", style.labels.get("room.more", "+ {n} more").format(n=len(left)),
                x=x0, y=y + 9, w=w, h=int(l_size) + 4, size=l_size, cut=l_cut, tone="soft",
                caps=True, tracking=1.6,
            )
        )  # fmt: skip
        reasons.append(
            Reason(
                kind="layout",
                code="room.rows_cut",
                params={"printed": len(shown), "more": len(left), "knob": "tiers"},
            )
        )
    # A short ledger leaves slack (GAP-65). The foot's block is the room's own axis (its second
    # consumer) when the row asks for one and the slack holds it; the ground word follows by
    # the same measure as in the room. Neither is a filler: both are blocks the room already has.
    slack = h - (y + _MORE_PX if left else y)
    if spec.axis and len(items) >= spec.axis_min_items and slack >= spec.axis_px + spec.gap_px:
        _axis(out, style, spec, items, x0=x0, w=w, y=h - spec.axis_px)
        reasons.append(
            Reason(
                kind="layout",
                code="room.slack",
                params={"slack_px": int(slack), "filled_by": "axis", "knob": "axis"},
            )
        )
    ground, ground_params = _ground(style, spec, topic, out, x0=x0, w=w, h=h)
    if ground is not None:
        out.insert(0, ground)
    if ground_params.get("why") != "off":
        reasons.append(Reason(kind="layout", code="room.ground", params=ground_params))
    if top:
        out = [one.model_copy(update={"y_px": one.y_px + top}) for one in out]
    return Room(
        primitives=out,
        placed=[one.item_id for one in shown],
        left=[one.item_id for one in left],
        reasons=reasons,
        height_px=h,
    )
