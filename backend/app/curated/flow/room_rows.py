"""The room's ranked rows and their measured height (a followed topic's ledger)."""

from __future__ import annotations

from collections.abc import Sequence

from app.curated.contracts.desk_records import RoomSpec, RoomTier
from app.curated.contracts.facts import ItemFacts
from app.curated.contracts.page_plan import Primitive
from app.curated.contracts.style import Frame, Style
from app.curated.contracts.title_key import display_title

from .form_primitives import _lines, _text
from .room_support import _bars, _row, _shape, weight_of


def _restates(item: ItemFacts) -> bool:
    """Whether a summary only repeats its headline (GAP-47): it prints once, not twice."""
    brief = (item.brief or "").casefold().strip()
    return not brief or brief.startswith(item.title.casefold()[:40])


def _row_height(
    style: Style, spec: RoomSpec, tier: RoomTier, item: ItemFacts, w: int, *, frame: Frame
) -> int:
    pad = 12
    t_size, t_line, t_cut = _row(style, tier.row_type, "row-title", frame=frame)
    gutter = 52
    strip = 14 * (spec.tick_px + spec.tick_gap_px) + 24
    title = _lines(
        display_title(item.title), w - gutter - strip, int(t_size), t_cut, limit=8, balanced=True
    )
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
        title = _lines(
            display_title(item.title),
            w - gutter - strip,
            int(t_size),
            t_cut,
            limit=8,
            balanced=True,
        )
        text_y = cursor + pad
        heading = _text(
            "heading", display_title(item.title), x=x0 + gutter, y=text_y, w=w - gutter - strip,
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
        if n > 0:
            pitch = spec.tick_px + spec.tick_gap_px
            out.append(
                _shape(
                    _bars(n, tick=spec.tick_px, gap=spec.tick_gap_px, high=spec.gauge_px - 4),
                    x=x0 + w - n * pitch, y=cursor + pad + 4, w=n * pitch,
                    h=spec.gauge_px - 4, group="room:strip",
                )
            )  # fmt: skip
        cursor += cost + (after_px if rank - first + 1 < len(shown) else 0)
    return cursor - y
