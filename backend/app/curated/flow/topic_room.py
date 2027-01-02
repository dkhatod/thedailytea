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
from app.curated.contracts.title_key import title_key

from .form_primitives import _text, _width
from .room_axis import _axis
from .room_lead import lead as _lead
from .room_photo import photo_ground
from .room_rows import _row_height as _row_height
from .room_rows import _rows as _rows
from .room_support import _row, weight_of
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


def _unique_titles(items: Sequence[ItemFacts], reasons: list[Reason]) -> list[ItemFacts]:
    """One normalized title per room: keep the first (highest-ranked) and state the drop."""
    kept: list[ItemFacts] = []
    seen: dict[str, str] = {}
    for one in items:
        key = title_key(one.title, byline=one.creator.name)
        winner = seen.get(key) if key else None
        if winner is not None:
            reasons.append(
                Reason(
                    kind="layout",
                    code="room.title_duplicate",
                    params={"dropped": one.item_id, "kept": winner, "parameter": "title_key"},
                )
            )
            continue
        if key:
            seen[key] = one.item_id
        kept.append(one)
    return kept


def tier_of(spec: RoomSpec, weight: int) -> RoomTier:
    """The widest tier the lead's weight reaches: tiers run widest first, the last states 0."""
    return next(one for one in spec.tiers if weight >= one.min_weight)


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
    ledger_total: int | None = None,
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
            total=ledger_total,
        )  # fmt: skip
    items = _unique_titles(items, reasons)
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
    y += _lead(
        out, style, spec, tier, lead, x0=x0, w=w, y=y, limit_y=h, reasons=reasons, frame=frame
    )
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
    y += _rows(
        out,
        style,
        spec,
        tier,
        shown,
        x0=x0,
        w=w,
        y=y,
        costs=row_cost,
        frame=frame,
        findings=reasons,
    )
    if left:
        label_h = int(label_size) + 4
        label_y = y + 9
        if label_y + label_h <= h:
            out.append(
                _text(
                    "label",
                    (style.labels.get("room.more", "+ {n} more").format(n=len(left))),
                    x=x0,
                    y=label_y,
                    w=w,
                    h=label_h,
                    size=label_size,
                    cut=label_cut,
                    tone="soft",
                    caps=True,
                    tracking=1.6,
                )
            )
            y += _MORE_PX
        else:
            reasons.append(
                Reason(
                    kind="layout",
                    code="room.block_dropped",
                    params={"block": "more", "why": "no_room", "parameter": "box_height"},
                )
            )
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


def _ledger(
    style: Style,
    spec: RoomSpec,
    items: Sequence[ItemFacts],
    *,
    first: int,
    box: tuple[int, int, int, int],
    topic: str,
    frame: Frame,
    total: int | None = None,
) -> Room:
    """The room's books: the stories it had no room for, ranked on, on the paper's daylight.

    The negotiation is the sheet's own: tiers run largest type first, and the first whose whole
    list fits prints; none fitting prints the smallest and states what it left. The page states
    its ink (`room.ledger`), so the ground follows the page and no engine line names a desk.
    """
    x0, top, w, h = box
    if not items:
        return Room(primitives=[], reasons=[])
    dropped: list[Reason] = []
    items = _unique_titles(list(items), dropped)
    out: list[Primitive] = []
    remaining = len(items) if total is None else max(len(items), total - len(dropped))
    count = _counted(style, "room.ledger.head", remaining, "{n} more stories")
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
    if not left and len(shown) > 1 and not axis_will_fill and spare > spec.gap_px * 4:
        share_px = max(0, min(spare // (len(shown) + 1), 140))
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
        ),
        *dropped,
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
        findings=reasons,
    )
    if left:
        l_size, _, l_cut = _row(style, spec.label_type, "label", frame=frame)
        label_h = int(l_size) + 4
        label_y = y + 9
        if label_y + label_h <= h:
            out.append(
                _text(
                    "label", style.labels.get("room.more", "+ {n} more").format(n=len(left)),
                    x=x0, y=label_y, w=w, h=label_h, size=l_size, cut=l_cut, tone="soft",
                    caps=True, tracking=1.6,
                )
            )  # fmt: skip
        else:
            reasons.append(
                Reason(
                    kind="layout",
                    code="room.block_dropped",
                    params={"block": "more", "why": "no_room", "parameter": "box_height"},
                )
            )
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
