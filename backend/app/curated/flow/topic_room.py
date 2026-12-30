"""A followed topic as a room (DK0554, ADR-0121): the page negotiates with its stories.

The stories offer a headline, a summary, the outlets and a date. The room asks what fits. One lead
breadth picks a **tier** (a quiet night sets its headline huge, a busy night lists more), the blocks
are measured on the font's own advances, and a block that cannot fit is dropped with a `{kind, code,
params}` reason, never silently. Everything a designer tunes (the tiers, the type rows, the gauge's
tick, the ground, the axis) is the desk row's `RoomSpec`; nothing here names a desk or a topic.

The hierarchy is the design: the headline leads; breadth ranks the rows and picks the tier but
prints small (one tick per newsroom), and the outlets' names are a footnote.
"""

from __future__ import annotations

import math
from collections.abc import Mapping, Sequence
from dataclasses import dataclass, field

from app.curated.contracts.common import JsonScalar, Reason
from app.curated.contracts.desk_records import RoomSpec, RoomTier
from app.curated.contracts.facts import ItemFacts
from app.curated.contracts.page_plan import Palette, Primitive
from app.curated.contracts.style import Frame, Style

from .form_primitives import _lines, _text, _width
from .room_axis import _axis
from .room_monument import _monument
from .room_photo import photo_ground
from .room_support import _bars, _day, _row, _shape, weight_of
from .screen_furniture import cut_of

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


def tier_of(spec: RoomSpec, weight: int) -> RoomTier:
    """The widest tier the lead's weight reaches: tiers run widest first, the last states 0."""
    return next(one for one in spec.tiers if weight >= one.min_weight)


def _restates(item: ItemFacts) -> bool:
    """Whether a summary only repeats its headline (GAP-47): it prints once, not twice."""
    brief = (item.brief or "").casefold().strip()
    return not brief or brief.startswith(item.title.casefold()[:40])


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
            first=len(set(seated)) + 1, box=box, topic=topic, frame=frame,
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
                "parameter": "tiers",
            },
        )
    )
    x0, top, w, h = box
    out: list[Primitive] = []

    label_size, _, label_cut = _row(style, spec.label_type, "label", frame=frame)
    y = 0
    y += _head(out, style, spec, items, topic, x0=x0, w=w, y=y, frame=frame)
    y += spec.gap_px
    y += _lead(out, style, spec, tier, lead, x0=x0, w=w, y=y, reasons=reasons, frame=frame)
    y += spec.gap_px

    # The lead leaves the rows (at least `min_rows`) first, then the dated axis; a drop says why.
    room_px = h - y
    axis_px = spec.axis_px + spec.gap_px
    row_cost = [_row_height(style, spec, tier, one, w, frame=frame) for one in rest]
    floor = sum(row_cost[: spec.min_rows]) + (_MORE_PX if len(rest) > spec.min_rows else 0)
    use_axis = spec.axis and len(items) >= spec.axis_min_items
    if use_axis and room_px - axis_px < floor:
        use_axis = False
        reasons.append(
            Reason(
                kind="layout",
                code="room.block_dropped",
                params={"block": "axis", "why": "no_room", "parameter": "axis_px"},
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
    y += _rows(out, style, spec, tier, shown, x0=x0, w=w, y=y, costs=row_cost, frame=frame)
    if left:
        out.append(
            _text(
                "label",
                (style.labels.get("room.more", "+ {n} more").format(n=len(left))),
                x=x0,
                y=min(y + 9, h - int(label_size) - 4),  # never below the content foot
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
                params={"printed": len(shown), "more": len(left), "parameter": "min_rows"},
            )
        )
    if use_axis:
        _axis(out, style, spec, items, x0=x0, w=w, y=h - spec.axis_px, frame=frame)
    # The ground is set last, where blocks leave most air (GAP-58): the least covered band wins.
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
        params = {**ground_params, **why}
        if ground is None and photo_reason is not None and ground_params.get("why") == "covered":
            params.update(
                {
                    "ground": "word",
                    "why": photo_reason.params["why"],
                    "word": "none",
                }
            )
        reasons.append(Reason(kind="layout", code="room.ground", params=params))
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

    The word starts as wide as the sheet; its three candidate bands (head, middle, foot) are scored
    by the share of the ink box real text covers, and the least covered wins (the foot on a tie: a
    printer's folio). When even that band is covered above `ground_max_cover`, the word steps down
    (`ground_steps`); no clear band, no word (GAP-67).
    """
    if spec.ground == "none" or not topic:
        return None, {"ground": "none", "why": "off"}
    cut = cut_of(style, spec.ground_type, fallback="label")
    word = topic.upper()
    unit = max(1, _width(word, cut, 100))
    full = min(w * 1.0 / unit * 100, h * 0.5)
    pad = 4
    texts = [one for one in placed if one.type == "text"]
    blocked = [
        one
        for one in placed
        if one.type == "rule" or (one.type == "text" and (one.size_px or 0) <= 14)
    ]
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

        def collides(y: float, size: float = size) -> bool:
            top, bottom = y + size * _INK_TOP, y + size * _INK_BOTTOM
            return any(
                min(bottom, one.y_px + one.h_px + pad) - max(top, one.y_px - pad) > 0
                and min(x0 + w, one.x_px + one.w_px + pad) - max(x0, one.x_px - pad) > 0
                for one in blocked
            )

        bands = {
            "foot": h - size * _INK_BOTTOM,
            "middle": (h - size) * 0.5,
            "head": 0.0,
        }
        ranked = sorted(bands, key=lambda key: covered(bands[key]))
        name = next((key for key in ranked if not collides(bands[key])), ranked[0])
        if collides(bands[name]):
            best = (size, name, 1.0, bands[name])
            continue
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
        "parameter": "ground_max_cover",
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
            h_px=math.ceil(size * _INK_BOTTOM),  # the box ends at the capitals' foot: no descenders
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
    frame: Frame,
) -> int:
    size, _, cut = _row(style, spec.head_type, "label", frame=frame)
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
    frame: Frame,
) -> int:
    """The headline, its summary, and the small gauge: one tick for every newsroom that filed."""
    top = y
    k_size, _, k_cut = _row(style, spec.label_type, "label", frame=frame)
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
        spent, arranged = _monument(
            out, style, spec, tier.numeral_type, outlets, x0=x0, w=w, y=y, frame=frame
        )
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
                        "parameter": "monument_arrangements",
                    },
                )
            )
        else:
            reasons.append(
                Reason(
                    kind="layout",
                    code="room.block_dropped",
                    params={
                        "block": "monument",
                        "why": "no_room",
                        "parameter": "monument_min_pitch_px",
                    },
                )
            )
    h_size, h_line, h_cut = _row(style, tier.headline_type, "title", frame=frame)
    base_size, base_line = int(h_size), h_line
    fit_size = base_size
    lines = _lines(lead.title, w, fit_size, h_cut)
    while len(lines) > 8 and fit_size > max(24, int(base_size * 0.55)):
        fit_size -= 2
        lines = _lines(lead.title, w, fit_size, h_cut)
    h_size = fit_size
    h_line = max(1, round(base_line * fit_size / base_size))
    headline = _text(
        "title", lead.title, x=x0, y=y, w=w, h=h_line * len(lines), size=h_size, cut=h_cut,
        tone="chalk", lines=lines, slot="lead",
    )  # fmt: skip
    out.append(headline.model_copy(update={"item_id": lead.item_id, "group_id": "room:item"}))
    y += h_line * len(lines) + 14
    if _restates(lead):
        reasons.append(
            Reason(kind="layout", code="room.summary_dropped", params={"why": "restates_title"})
        )
    else:
        s_size, s_line, s_cut = _row(style, spec.summary_type, "row-summary", frame=frame)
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
        m_size, m_line, m_cut = _row(style, spec.meta_type, "row-meta", frame=frame)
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


def _row_height(
    style: Style, spec: RoomSpec, tier: RoomTier, item: ItemFacts, w: int, *, frame: Frame
) -> int:
    pad = 12
    t_size, t_line, t_cut = _row(style, tier.row_type, "row-title", frame=frame)
    gutter = 52
    strip = 14 * (spec.tick_px + spec.tick_gap_px) + 24
    title = _lines(item.title, w - gutter - strip, int(t_size), t_cut, limit=8)
    h = pad * 2 + t_line * len(title)
    if tier.row_summary and not _restates(item):
        s_size, s_line, s_cut = _row(style, spec.summary_type, "row-summary", frame=frame)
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
    frame: Frame,
    after_px: int = 0,
) -> int:
    pad, gutter = 12, 52
    strip = 14 * (spec.tick_px + spec.tick_gap_px) + 24
    t_size, t_line, t_cut = _row(style, tier.row_type, "row-title", frame=frame)
    l_size, _, l_cut = _row(style, spec.label_type, "label", frame=frame)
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
        out.append(heading.model_copy(update={"item_id": item.item_id, "group_id": "room:item"}))
        text_y += t_line * len(title)
        if tier.row_summary and not _restates(item):
            s_size, s_line, s_cut = _row(style, spec.summary_type, "row-summary", frame=frame)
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
            m_size, m_line, m_cut = _row(style, spec.meta_type, "row-meta", frame=frame)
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
        cursor += cost + (after_px if rank - first + 1 < len(shown) else 0)
    return cursor - y


def _ledger(
    style: Style,
    spec: RoomSpec,
    items: Sequence[ItemFacts],
    *,
    first: int,
    box: tuple[int, int, int, int],
    topic: str,
    frame: Frame,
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
    y = (
        _head(out, style, spec, items, topic, x0=x0, w=w, y=0, counts=count, frame=frame)
        + spec.gap_px
    )
    room_px = h - y
    chosen, costs = spec.tiers[-1], []
    for tier in spec.tiers:
        costs = [_row_height(style, spec, tier, one, w, frame=frame) for one in items]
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
    spare = room_px - used
    axis_will_fill = bool(
        spec.axis and len(items) >= spec.axis_min_items and spare >= spec.axis_px + spec.gap_px
    )
    share_px = 0
    if not left and shown and not axis_will_fill and spare > spec.gap_px * 4:
        share_px = max(0, spare // (len(shown) + 1))
        y += share_px
    reasons = [
        Reason(
            kind="layout",
            code="room.ledger",
            params={
                "ink": spec.ink,
                "tier": chosen.name,
                "rows": len(shown),
                "fill": round((y + used) / h, 2),
                "parameter": "tiers",
            },
        )
    ]
    y += _rows(
        out,
        style,
        spec,
        chosen,
        shown,
        x0=x0,
        w=w,
        y=y,
        costs=costs,
        first=first,
        frame=frame,
        after_px=share_px,
    )
    if left:
        l_size, _, l_cut = _row(style, spec.label_type, "label", frame=frame)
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
                params={"printed": len(shown), "more": len(left), "parameter": "tiers"},
            )
        )
    # A short ledger leaves slack (GAP-65): the room's own axis (its second consumer) when the
    # row asks and slack holds; the ground word follows the same measure as in the room.
    slack = h - (y + _MORE_PX if left else y)
    if spec.axis and len(items) >= spec.axis_min_items and slack >= spec.axis_px + spec.gap_px:
        _axis(out, style, spec, items, x0=x0, w=w, y=h - spec.axis_px, frame=frame)
        reasons.append(
            Reason(
                kind="layout",
                code="room.slack",
                params={"slack_px": int(slack), "filled_by": "axis", "parameter": "axis"},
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
