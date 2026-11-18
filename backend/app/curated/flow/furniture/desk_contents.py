"""How a desk prints on the contents page (§14.7): its row, and the minutes below the list.

The contents page's fit plumbing lives in `contents.py`; this module owns the desk-specific
content, because a desk row is a different piece from a feature row:

- one row a desk — its number, name, format, one line of what it holds and its page;
- one line and no page for a desk with nothing new, with its structured reason
  (`desk/empty/no_new_items` with the date the plan states, or `desk/empty/no_room`);
- below the list, each desk's minutes of the sitting and the room reason it got them by
  (§14.4), then one note on why the order is the reader's (§14.5).

Every number comes from the plan: `given_minutes` for the sitting, the room reasons' params
for the share, the desk's items for what it holds. Nothing here types a number or a day.
"""

from __future__ import annotations

from collections.abc import Mapping

from app.curated.contracts.common import Reason
from app.curated.contracts.editorial import DeskPlan, EditorialPlan
from app.curated.contracts.facts import ItemFacts
from app.curated.contracts.style import Frame, Style, TypeScale
from app.curated.typeset import Cut

from .. import desks
from ..blocks import Part
from .page import render

#: One rendered row: the item it names (None for a desk) and its measured parts.
Row = tuple[str, list[Part]]

#: One block below the desk list: the group the plan knows it by, and its measured parts.
Tail = tuple[str, list[Part]]

#: The two groups the minutes below the list print under: a desk's minutes, the order note.
MINUTES = "contents:minutes"
ORDER_NOTE = "contents:order"

#: The note below the desk list when the style states none (§14.5).
DEFAULT_ORDER = (
    "Desks print in the order you set, every day. Room changes the pages a desk takes, "
    "never its place."
)

#: The room reasons' default sentences, with the plan's params filled in. A style may word
#: them its own way; the numbers always come from the reason, never from this table.
ROOM_WHY: dict[str, str] = {
    "usual": "a usual share of {usual} min",
    "lead": "holds the lead",
    "pooled": "{minutes} min pooled from other desks",
    "heavy_day": "a heavy day",
    "quiet_day": "a quiet day",
    "empty": "no room in the sitting today",
}

#: A desk row's key: it finds the desk's page, and it is not an item.
DESK_KEY = "_desk:"


def item_of(key: str) -> str | None:
    """The item a contents row prints, or None for a desk's row (a desk is not an item)."""
    return None if key.startswith(DESK_KEY) else key


def desk_rows(
    style: Style,
    plan: EditorialPlan,
    facts: Mapping[str, ItemFacts],
    cuts: Mapping[str, Cut],
    width: int,
    pages: Mapping[str, int],
    type_scale: TypeScale,
    *,
    empties: bool = True,
) -> list[Row]:
    """One row a desk: its number, name, line about itself and page, or its empty reason.

    A section with nothing new is one quiet line, and it prints only when the page has room for
    it: an empty section must never cost the paper a page (the owner's decision, 16 November).
    """
    out: list[Row] = []
    for number, desk in enumerate(plan.desks, start=1):
        if desk.empty is not None and not empties:
            continue
        page = pages.get(f"_desk:{desk.desk_id}", 0)
        values = {
            "desk.number": str(number),
            "desk.name": desk.name,
            "desk.page": str(page),
            # §14.7's row: the format, then one line of what the desk holds. Both come from
            # the plan; the format's name is the style's word for it.
            "desk.detail": " · ".join(
                one
                for one in (
                    desks.format_name(style, desk),
                    desks.detail(style, desk, len(desk.item_ids), facts=facts, ids=desk.item_ids),
                )
                if one
            ),
            "desk.empty": empty_line(style, desk),
        }
        block = "contents-desk-empty" if desk.empty is not None else "contents-desk"
        parts = render(style, block, values, width, cuts, type_scale=type_scale)
        out.append((f"_desk:{desk.desk_id}", parts))
    return out


def desk_tail(
    style: Style,
    plan: EditorialPlan,
    frame: Frame,
    cuts: Mapping[str, Cut],
) -> list[Tail]:
    """Below the desk list: each desk's minutes and why, then one note on the reader's order.

    §14.7 with §14.4: the minutes are the plan's `given_minutes` for the sitting, and the why
    is the desk's room reasons word for word, so no number is ever typed by hand. A format
    that costs page room and not sitting minutes says so instead.
    """
    if not plan.desks:
        return []
    width = frame.content_px
    scale = frame.type_scale
    out: list[Tail] = []
    for desk in plan.desks:
        parts = render(
            style,
            "contents-desk-minutes",
            {
                "desk.name": desk.name,
                "desk.minutes": minutes(desk),
                "desk.why": why(style, desk),
            },
            width,
            cuts,
            type_scale=scale,
        )
        out.append((MINUTES, parts))
    note = render(
        style,
        "contents-order-note",
        {"contents.order": style.labels.get("contents.order", DEFAULT_ORDER)},
        width,
        cuts,
        type_scale=scale,
    )
    out.append((ORDER_NOTE, note))
    return out


def minutes(desk: DeskPlan) -> str:
    """The desk's minutes of the sitting (§14.4), or the format's own answer when it has none."""
    if desk.format in ("feature", "briefing") or desk.empty is not None:
        return f"{desk.given_minutes} min of the sitting"
    return "no sitting minutes"


def why(style: Style, desk: DeskPlan) -> str:
    """Why the desk got the room it got: its room reasons in the style's own words."""
    if desk.empty is not None:
        # The desk's own line above already states the reason; the minutes row does not repeat it.
        return ""
    if desk.format not in ("feature", "briefing"):
        # A watch grid, an agenda and a digest cost page room, not sitting minutes (§14.4),
        # so the minutes cell already answers them; a share of 0 min would only be noise.
        return ""
    said = [_reason_words(style, reason) for reason in desk.reasons if reason.kind == "room"]
    return " · ".join(one for one in said if one)


def _reason_words(style: Style, reason: Reason) -> str:
    """One room reason as a sentence: the style's words, the reason's values."""
    default = ROOM_WHY.get(reason.code)
    if default is None:
        return ""
    sentence = style.labels.get(f"room.{reason.code}", default)
    for name, value in reason.params.items():
        sentence = sentence.replace("{" + name + "}", str(value))
    return sentence


def empty_line(style: Style, desk: DeskPlan) -> str:
    """The empty desk's one line, with the date the reason states when it states one.

    The design's sentence is `Listening — nothing new since Tuesday 10 November`, but the
    editor's `no_new_items` reason carries no date today: the line prints what the plan
    states and never invents a day (DK0410's gap note).
    """
    code = desk.empty or "no_new_items"
    reason = next((one for one in desk.reasons if one.kind == "desk" and one.code == code), None)
    date = reason.params.get("date") if reason is not None else None
    if date:
        return style.labels.get(f"desk.empty.{code}.since", "Nothing new since {date}.").replace(
            "{date}", str(date)
        )
    return desks.empty_line(style, desk)
