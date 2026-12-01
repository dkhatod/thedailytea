"""Continue the Watching desk on one dark plane below the anime bands.

A release band is not the whole desk. The same editorial Watching desk also holds
videos and show cards that have no aired episode band; this pass prints them as a
calm numbered list — title, channel and stated minutes — on the plane the anime
bands already own. It never adds a show, a minute or a channel the facts do not
state, and it leaves a page with no other material to its bands and credit.
"""

from __future__ import annotations

from collections.abc import Mapping

from app.curated.contracts.common import Reason
from app.curated.contracts.editorial import EditorialPlan
from app.curated.contracts.facts import ItemFacts
from app.curated.contracts.page_plan import PagePlan, Primitive, PrimitiveRef, TextLine
from app.curated.contracts.style import Frame, Style

from .composition_facts import floor_of
from .form_primitives import _lines, _text
from .plan import palette_for_look

FURNITURE = frozenset({"credit", "folio"})


def _franchises(primitives: list[Primitive]) -> set[str]:
    out: set[str] = set()
    for primitive in primitives:
        group = str(primitive.group_id or "")
        parts = group.split(":")
        # A band marks its show `franchise:<id>:title`; a wall cover marks it `wall:<id>`.
        # Both name the same show, so a wall's own covers count as printed.
        if len(parts) >= 3 and parts[0] in ("franchise", "wall"):
            out.add(":".join(parts[1:3]))
    return out


def _channel(item: ItemFacts) -> str:
    """The channel the source names, never the show's title as a fake channel."""
    if item.kind == "video" and item.creator is not None:
        return item.creator.name
    return item.source_name or item.outlet or ""


def _fact_line(item: ItemFacts, words: Mapping[str, str]) -> str | None:
    """An aired episode or a stated runtime; never a counted fallback minute."""
    if item.episode is not None:
        word = words.get("watch.list.episode", "")
        return word.format(episode=item.episode) if word else None
    if item.length is not None and item.length.source == "stated" and item.length.value > 0:
        word = words.get("watch.list.minutes", "")
        return word.format(minutes=item.length.value) if word else None
    return None


def _head(
    floors: Mapping[str, int], style: Style, frame: Frame, narrow: bool, count: int
) -> list[Primitive]:
    words = style.labels
    token = style.tokens.form.root["plane.watch"]
    cuts = token.cuts
    x = floor_of(floors, "list_x", narrow, 16)
    y = floor_of(floors, "list_y", narrow, 120)
    size = floor_of(floors, "list_head_size", narrow, 20)
    head = _text(
        "masthead",
        words.get("watch.list.head", "Watching"),
        x=x,
        y=y,
        w=frame.width_px - 2 * x,
        h=size + 6,
        size=size,
        cut=cuts["display"],
    )
    desk = _text(
        "label",
        words.get("watch.list.count", "").format(count=count),
        x=x,
        y=y + size + 8,
        w=frame.width_px - 2 * x,
        h=12,
        size=floor_of(floors, "list_meta_size", narrow, 8),
        cut=cuts["text"],
        tone="accent",
    )
    return [head, desk]


def _rows(
    items: list[ItemFacts],
    *,
    floors: Mapping[str, int],
    style: Style,
    frame: Frame,
    narrow: bool,
    start_y: int,
) -> list[Primitive]:
    words = style.labels
    cuts = style.tokens.form.root["plane.watch"].cuts
    x = floor_of(floors, "list_x", narrow, 16)
    title_x = floor_of(floors, "list_title_x", narrow, 44)
    gap = floor_of(floors, "list_gap", narrow, 52)
    title_size = floor_of(floors, "list_title_size", narrow, 14)
    meta_size = floor_of(floors, "list_meta_size", narrow, 8)
    minutes_w = floor_of(floors, "list_minutes_w", narrow, 48)
    title_w = frame.width_px - title_x - minutes_w - x
    number_word = words.get("watch.list.number", "")
    out: list[Primitive] = []
    for index, item in enumerate(items):
        y = start_y + index * gap
        out.append(
            _text(
                "label",
                number_word.format(number=index + 1),
                x=x,
                y=y,
                w=title_x - x - 8,
                h=12,
                size=meta_size,
                cut=cuts["text"],
                tone="accent",
            )
        )
        title = item.title or ""
        lines = _lines(title, title_w, title_size, cuts["display"], 0.0, limit=2)
        out.append(
            _text(
                "title",
                " ".join(line.text for line in lines),
                x=title_x,
                y=y,
                w=title_w,
                h=title_size * len(lines) + 2,
                size=title_size,
                cut=cuts["display"],
                lines=[TextLine(text=line.text, width_px=line.width_px) for line in lines],
            )
        )
        channel = _channel(item)
        if channel:
            out.append(
                _text(
                    "label",
                    channel,
                    x=title_x,
                    y=y + title_size * len(lines) + floor_of(floors, "list_channel_gap", narrow, 2),
                    w=title_w - minutes_w,
                    h=11,
                    size=meta_size,
                    cut=cuts["text"],
                    tone="soft",
                )
            )
        fact_line = _fact_line(item, words)
        if fact_line:
            out.append(
                _text(
                    "label",
                    fact_line,
                    x=frame.width_px - x - minutes_w,
                    y=y,
                    w=minutes_w,
                    h=11,
                    size=meta_size,
                    cut=cuts["text"],
                    align="right",
                )
            )
        out.append(
            Primitive(
                type="rule",
                role="rule",
                x_px=x,
                y_px=y + gap - 6,
                w_px=frame.width_px - 2 * x,
                h_px=1,
                tone="soft",
            )
        )
    return out


def with_watch_list(
    plan: PagePlan,
    editorial: EditorialPlan,
    facts: Mapping[str, ItemFacts],
    style: Style,
    frame: Frame,
) -> PagePlan:
    """Add the rest of the Watching desk on the department's own dark plane."""
    indices = [
        index
        for index, page in enumerate(plan.pages)
        if str(page.section or "").startswith("watch")
    ]
    if not indices:
        return plan
    printed = {
        franchise
        for index in indices
        for franchise in _franchises(list(plan.pages[index].primitives))
    }
    ids = [
        item_id
        for desk in editorial.desks
        if desk.desk_id == "watching"
        for item_id in desk.item_ids
    ]
    items = [
        facts[item_id]
        for item_id in ids
        if item_id in facts
        and (facts[item_id].series_id or "") not in printed
        and (facts[item_id].title or "")
    ]
    if not items:
        return plan

    narrow = frame.width_px < 500
    floors = dict(style.tokens.form.root["plane.watch"].floor_px)
    look = style.look("watch")
    palette = palette_for_look(style, look) if look is not None else None
    pages = list(plan.pages)
    for index in indices:
        page = pages[index]
        primitives = list(page.primitives)
        remaining = [one for one in primitives if one.role not in FURNITURE]
        # The art is the page's own mass: the list follows it. A masthead was the proxy
        # until the masthead left the wall page (it is the cover's alone), and the proxy
        # then wiped the wall (RULING-L2.7 catch 2's fix).
        has_art = any(one.type == "picture" for one in remaining)
        # The list ends above the flow's own foot: the folio's band is furniture's alone,
        # so a row or its closing rule never prints into it (A1's boundary).
        folio_y = min(
            (one.y_px for one in primitives if one.role in FURNITURE),
            default=frame.height_px - frame.margin_bottom_px,
        )
        foot_y = min(folio_y, frame.height_px - frame.margin_bottom_px)
        gap = floor_of(floors, "list_gap", narrow, 52)
        if remaining and has_art:
            # The anime already own this plane; the list follows their last pixel.
            start = max(
                one.y_px + one.h_px
                for one in remaining
                if one.role != "ground" and one.type != "rule"
            ) + floor_of(floors, "band_label_y", narrow, 14)
        else:
            # A desk page that never fired a band has no cream list to keep.
            remaining = []
            start = (
                floor_of(floors, "list_y", narrow, 120)
                + floor_of(floors, "list_head_size", narrow, 20)
                + 28
            )
        fit = max(0, (foot_y - start - 8) // gap)
        page_items = items[:fit]
        # A page that already prints the section's head (a flag, a masthead) does not say it
        # twice; a page that prints only its art gets the list's own head.
        has_title_head = any(one.role == "masthead" for one in remaining)
        continued = [
            *remaining,
            *(
                _head(floors, style, frame, narrow, len(page_items))
                if not has_title_head and page_items
                else []
            ),
            *_rows(
                page_items,
                floors=floors,
                style=style,
                frame=frame,
                narrow=narrow,
                start_y=start,
            ),
        ]
        pages[index] = page.model_copy(
            update={
                "stock": True,
                "palette": palette if page.palette is None else page.palette,
                "primitives": [
                    *continued,
                    *[one for one in primitives if one.role in FURNITURE],
                ],
            }
        )
    return plan.model_copy(
        update={
            "pages": pages,
            "reading_order": [
                PrimitiveRef(page_n=page.n, index=index)
                for page in pages
                for index in range(len(page.primitives))
            ],
            "findings": [
                *plan.findings,
                Reason(
                    kind="editor",
                    code="watch.list.continued",
                    params={"items": len(items)},
                ),
            ],
        }
    )
