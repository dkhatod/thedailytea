"""The room lead: headline, summary and gauge fitted to the box height.

One job: fit the lead inside its box by stepping the whole-word headline down and dropping
the lower blocks with a structured reason when the remaining height cannot hold them.
"""

from __future__ import annotations

from app.curated.contracts.common import Reason
from app.curated.contracts.desk_records import RoomSpec, RoomTier
from app.curated.contracts.facts import ItemFacts
from app.curated.contracts.page_plan import Primitive, TextLine
from app.curated.contracts.style import Frame, Style
from app.curated.contracts.title_key import display_title
from app.curated.typeset.lines import fit_lines

from .form_primitives import _cut, _lines, _text, line_px_for
from .room_monument import _monument
from .room_rows import _restates
from .room_support import _bars, _day, _row, _shape


def lead(
    out: list[Primitive],
    style: Style,
    spec: RoomSpec,
    tier: RoomTier,
    lead: ItemFacts,
    *,
    x0: int,
    w: int,
    y: int,
    limit_y: int,
    reasons: list[Reason],
    frame: Frame,
) -> int:
    """The headline, its summary, and the small gauge: one tick for every newsroom that filed.

    The lead negotiates inside its box: the title steps down in whole words and the lower
    blocks drop with a structured reason when the remaining height cannot hold them. Every
    primitive ends at or above limit_y, so the reader never clips a line or a note.
    """
    top = y
    floor_size = max(1, int(getattr(getattr(style.tokens, "space", None), "read_floor_px", 11)))
    k_size, _, k_cut = _row(style, spec.label_type, "label", frame=frame)
    kicker_h = int(k_size) + 4
    kicker = style.labels.get("room.kicker", "Lead · published {day}").format(day=_day(lead))
    if y + kicker_h <= limit_y:
        out.append(
            _text(
                "label", kicker, x=x0, y=y, w=w, h=kicker_h, size=k_size, cut=k_cut,
                tone="accent", caps=True, tracking=1.6,
            )
        )  # fmt: skip
    else:
        reasons.append(
            Reason(
                kind="layout",
                code="room.block_dropped",
                params={"block": "kicker", "why": "no_room", "parameter": "box_height"},
            )
        )
    y += int(k_size) + 12
    outlets = lead.coverage.outlets if lead.coverage else ()
    monument = False
    if tier.numeral_type and len(outlets) >= 2:
        probe: list[Primitive] = []
        spent, arranged = _monument(
            probe, style, spec, tier.numeral_type, outlets, x0=x0, w=w, y=y, frame=frame
        )
        if spent > 0 and probe:
            spent = max(spent, max(one.y_px + one.h_px for one in probe) - y)
        if spent > 0 and y + spent + floor_size + 4 <= limit_y:
            out.extend(probe)
            monument = True
            y += spent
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
        elif spent > 0:
            reasons.append(
                Reason(
                    kind="layout",
                    code="room.block_dropped",
                    params={"block": "monument", "why": "no_room", "parameter": "box_height"},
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
    h_size, _, h_cut = _row(style, tier.headline_type, "title", frame=frame)
    title_text = display_title(lead.title)
    fitted, _ = fit_lines(
        title_text, _cut(h_cut), float(h_size), float(w), floor_share=0.55, findings=reasons
    )
    base_size = max(24, int(fitted))
    fit_size = base_size
    lines = _lines(title_text, w, fit_size, h_cut, balanced=True)
    fit_floor = max(24, int(base_size * 0.55), floor_size)
    while len(lines) > 8 and fit_size > fit_floor:
        fit_size -= 2
        lines = _lines(title_text, w, fit_size, h_cut, balanced=True)
    restates = _restates(lead)
    sm: list[TextLine] = []
    deck_h = 0
    s_size, s_cut = 0.0, ""
    if restates:
        reasons.append(
            Reason(kind="layout", code="room.summary_dropped", params={"why": "restates_title"})
        )
    else:
        s_size, s_line, s_cut = _row(style, spec.summary_type, "row-summary", frame=frame)
        sm = _lines((lead.brief or ""), int(w * 0.8), int(s_size), s_cut, limit=3, ellipsis=True)
        deck_h = round(s_line * len(sm))
    show_summary = not restates and deck_h > 0
    show_gauge = bool(outlets) and not monument
    show_note = bool(outlets)
    names: list[TextLine] = []
    names_h = 0
    m_size, m_cut = 0.0, ""
    if outlets:
        m_size, m_line, m_cut = _row(style, spec.meta_type, "row-meta", frame=frame)
        names = _lines(
            " · ".join(outlets), int(w * 0.9), int(m_size), m_cut, limit=2, ellipsis=True
        )
        names_h = round(m_line * len(names))
    gauge_h = max(spec.gauge_px, 5 + int(k_size) + 4)
    available = max(0, limit_y - y)

    def layout(size: int, summary: bool, gauge: bool, note: bool):
        lines_here = _lines(title_text, w, size, h_cut, balanced=True)
        line_h = max(1, round(line_px_for("title", size)))
        headline_h = line_h * len(lines_here)
        cursor = headline_h + 14
        last = headline_h
        if summary:
            last = cursor + deck_h
            cursor += deck_h + 14
        if gauge:
            last = cursor + gauge_h
            cursor += spec.gauge_px + 10
        if note:
            last = cursor + names_h
        return lines_here, headline_h, last

    active = [show_summary, show_gauge, show_note]

    def search(start: int, floor: int):
        for size in range(start, floor - 1, -1):
            found = layout(size, active[0], active[1], active[2])
            if found[2] <= available:
                return size, found[0], found[1]
        return None

    chosen = search(int(fit_size), fit_floor)
    for index, block in ((2, "note"), (1, "gauge"), (0, "summary")):
        if chosen is not None:
            break
        if not active[index]:
            continue
        active[index] = False
        reasons.append(
            Reason(
                kind="layout",
                code="room.block_dropped",
                params={"block": block, "why": "no_room", "parameter": "box_height"},
            )
        )
        chosen = search(int(fit_size), fit_floor)
    if chosen is None:
        for size in range(fit_floor - 1, floor_size - 1, -1):
            found = layout(size, False, False, False)
            if found[2] <= available:
                chosen = (size, found[0], found[1])
                break
    if chosen is None:
        reasons.append(
            Reason(
                kind="layout",
                code="room.block_dropped",
                params={"block": "lead", "why": "no_room", "parameter": "box_height"},
            )
        )
        return max(0, min(y, limit_y) - top)
    h_size, lines, headline_h = chosen
    if h_size < base_size:
        reasons.append(
            Reason(
                kind="layout",
                code="room.head_stepped",
                params={
                    "from_px": base_size,
                    "to_px": h_size,
                    "box_px": int(limit_y),
                    "parameter": "box_height",
                },
            )
        )
    show_summary, show_gauge, show_note = active
    headline = _text(
        "title", display_title(lead.title), x=x0, y=y, w=w, h=headline_h,
        size=h_size, cut=h_cut, tone="chalk", lines=lines, slot="lead",
    )  # fmt: skip
    out.append(headline.model_copy(update={"item_id": lead.item_id, "group_id": "room:item"}))
    y += headline_h + 14
    if show_summary:
        out.append(
            _text(
                "deck", lead.brief or "", x=x0, y=y, w=int(w * 0.8), h=deck_h,
                size=s_size, cut=s_cut, tone="soft", lines=sm,
            )
        )  # fmt: skip
        y += deck_h + 14
    if outlets:
        if show_gauge:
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
        if show_note:
            out.append(
                _text(
                    "note", " · ".join(outlets), x=x0, y=y, w=int(w * 0.9), h=names_h,
                    size=m_size, cut=m_cut, tone="soft", lines=names,
                )
            )  # fmt: skip
            y += names_h
    return max(0, min(y, limit_y) - top)
