"""The desks: the paper's fixed order, each printed once, in its own format (plan §8.0).

A desk is the reader's arrangement of the paper — News, Local, Watching, Listening, Long reads,
More — and it prints in the order the plan gives, every day. A desk with nothing new prints one
line in the contents and no page: the reader still sees it, and the paper still keeps its order.

Each format is style data: the block that prints its row, the block that prints its group head
and the words it prints come from the style, so a format changes without a change here. This
module only says which block a format reads and what the desk's own front states.
"""

from __future__ import annotations

from collections.abc import Mapping, Sequence
from datetime import UTC, date, datetime

from app.curated.contracts.editorial import DeskPlan, EditorialPlan
from app.curated.contracts.facts import ItemFacts
from app.curated.contracts.style import Style, TypeScale
from app.curated.typeset import Cut

from .blocks import Part
from .columns import Item
from .errors import FlowError
from .pieces import block_item, gap, item_words

#: The one column a desk's rows print in, as the rundown's block does (§5): a row is a line
#: of words with a count or a time at its right, and a frame column would wrap it.
DESK_BLOCK_PX = 520

#: The block that prints a format's row. A format is a template in the style.
FORMAT_ROW: dict[str, str] = {
    "briefing": "brief-row",
    "agenda": "agenda-row",
    "watch_grid": "watch-grid-cell",
    "feature": "digest-row",
    "digest": "digest-row",
}

#: The block that prints a format's group head (a day, a source), or `None` for a flat list.
FORMAT_GROUP: dict[str, str | None] = {
    "briefing": None,
    "agenda": "agenda-day",
    "watch_grid": None,
    "feature": "rundown-group",
    "digest": "rundown-group",
}

#: The space between two groups of a desk's rows, in px (§7.1's 12).
GROUP_GAP_PX = 12


def _label(style: Style, key: str, default: str) -> str:
    """A word from the style's label table, or the default when the style has none."""
    return style.labels.get(key, default)


def format_name(style: Style, desk: DeskPlan) -> str:
    """The format's name, as the desk front and the contents print it."""
    return _label(style, f"desk.format.{desk.format}", desk.format.replace("_", " ").title())


def detail(style: Style, desk: DeskPlan, count: int) -> str:
    """The desk's line about itself: how many items, and what the sitting gave it.

    Watching, Listening and the agenda format spend page room, not reading minutes (DK0391's
    handoff), so only a reading desk states minutes here.
    """
    minutes = str(desk.given_minutes)
    key = {
        "briefing": "desk.detail.briefs",
        "agenda": "desk.detail.events",
        "watch_grid": "desk.detail.watch",
        "digest": "desk.detail.items",
        "feature": "desk.detail.features",
    }[desk.format]
    default = {
        "briefing": "{n} briefs · {minutes} min",
        "agenda": "{n} events",
        "watch_grid": "{n} to watch",
        "digest": "{n} items",
        "feature": "{n} features · {minutes} min",
    }[desk.format]
    return _label(style, key, default).replace("{n}", str(count)).replace("{minutes}", minutes)


def empty_line(style: Style, desk: DeskPlan) -> str:
    """What the contents says for a desk that prints no page: its structured reason, in words."""
    reason = desk.empty or "no_new_items"
    return _label(style, f"desk.empty.{reason}", "Nothing new today")


def front(
    style: Style,
    desk: DeskPlan,
    *,
    number: int,
    count: int,
    width: int,
    cuts: Mapping[str, Cut],
    type_scale: TypeScale | None = None,
) -> tuple[Part, ...]:
    """A desk's front: its number and format once, its name once, and its line about itself.

    The name prints once and no eyebrow stands over it (the brief's rule): the desk front is
    the page's first words, and the reader's order is what the number and the heading say.
    """
    values = {
        "desk.line": _label(style, "desk.line", "Desk {n} · {format}")
        .replace("{n}", str(number))
        .replace("{format}", format_name(style, desk)),
        "desk.name": desk.name,
        "desk.detail": detail(style, desk, count),
    }
    item = block_item(
        style,
        "desk-head",
        values,
        width,
        cuts,
        type_scale=type_scale,
        group_id=f"desk:{desk.desk_id}",
    )
    return tuple(item.parts)


def rows(
    style: Style,
    desk: DeskPlan,
    facts: Mapping[str, ItemFacts],
    groups: Sequence[tuple[str, Sequence[str]]],
    *,
    width: int,
    cuts: Mapping[str, Cut],
    type_scale: TypeScale | None = None,
) -> list[Item]:
    """A desk's rows, in its format: briefs, events by day, watch tiles, or a digest.

    `groups` is the reading order's own groups, already narrowed to this desk: the digest
    prints each group's name and the number of rows under it, the other formats print the
    rows alone (a brief is a line, an event states its own day).
    """
    block = FORMAT_ROW.get(desk.format)
    if block is None:
        raise FlowError(f"the desk `{desk.desk_id}` has no format `{desk.format}`")
    if block not in style.blocks:
        raise FlowError(f"the style has no `{block}` block for the {desk.format} format")
    if desk.format == "agenda":
        return _agenda(style, facts, groups, width=width, cuts=cuts, type_scale=type_scale)
    items: list[Item] = []
    head_block = FORMAT_GROUP[desk.format]
    for label, ids in groups:
        present = [item_id for item_id in ids if item_id in facts]
        if not present:
            continue
        if items:
            items.append(gap(GROUP_GAP_PX))
        if head_block is not None:
            items.append(
                _group_head(style, head_block, label, len(present), width, cuts, type_scale)
            )
        for item_id in present:
            items.append(_row(style, block, facts[item_id], width, cuts, type_scale))
    return items


def returned_rows(
    style: Style,
    facts: Mapping[str, ItemFacts],
    ids: Sequence[str],
    *,
    width: int,
    cuts: Mapping[str, Cut],
    type_scale: TypeScale | None = None,
) -> list[Item]:
    """Items the cover did not hold, printed as rundown rows (page kit §5, "returned").

    A video lead's pairing prints on the cover or nowhere (§8.0): a cover that cannot hold it
    hands its items to the rows, so the paper still names what it printed beside the lead.
    """
    return [
        _row(style, "rundown-row", facts[item_id], width, cuts, type_scale)
        for item_id in ids
        if item_id in facts
    ]


def _agenda(
    style: Style,
    facts: Mapping[str, ItemFacts],
    groups: Sequence[tuple[str, Sequence[str]]],
    *,
    width: int,
    cuts: Mapping[str, Cut],
    type_scale: TypeScale | None = None,
) -> list[Item]:
    """The agenda: events in date order, one head a day, a row an event.

    An event with no date keeps its place at the end of the desk, under no day: the editor
    keeps it, so the paper prints it rather than dropping it.
    """
    dated = sorted(
        (facts[item_id] for _label, ids in groups for item_id in ids if item_id in facts),
        key=lambda item: (1, _NO_DATE) if item.when is None else (0, item.when.at),
    )
    items: list[Item] = []
    day: date | None = None
    for item in dated:
        when = item.when.at.date() if item.when else None
        if when != day:
            day = when
            if items:
                items.append(gap(GROUP_GAP_PX))
            items.append(
                _group_head(
                    style,
                    "agenda-day",
                    _day_name(style, when),
                    sum(1 for one in dated if (one.when.at.date() if one.when else None) == when),
                    width,
                    cuts,
                    type_scale,
                )
            )
        items.append(_row(style, "agenda-row", item, width, cuts, type_scale))
    return items


def _day_name(style: Style, day: date | None) -> str:
    """The agenda's day head: a weekday, a day and a month, or the paper's word for no date."""
    if day is None:
        return _label(style, "agenda.no_date", "No date")
    return (
        _label(style, "agenda.day", "{weekday} {day} {month}")
        .replace("{weekday}", day.strftime("%A"))
        .replace("{day}", str(day.day))
        .replace("{month}", day.strftime("%B"))
    )


def _group_head(
    style: Style,
    block: str,
    label: str,
    count: int,
    width: int,
    cuts: Mapping[str, Cut],
    type_scale: TypeScale | None,
) -> Item:
    """One group's head: its name, and how many rows it holds."""
    values = {
        "group.label": label,
        "group.count": _label(style, "desk.count", "{n}").replace("{n}", str(count)),
    }
    if block == "agenda-day":
        values = {"group.label": label, "group.count": ""}
    return block_item(style, block, values, width, cuts, type_scale=type_scale)


def _row(
    style: Style,
    block: str,
    facts: ItemFacts,
    width: int,
    cuts: Mapping[str, Cut],
    type_scale: TypeScale | None,
) -> Item:
    """One item of a desk's rows, in its format's block.

    A desk's rows are the rundown's rows, split per desk (DK0391's handoff), so they carry the
    `rundown` group: a page, the critic and `once` count them the same way as the rundown's.
    """
    return block_item(
        style,
        block,
        item_words(style, facts),
        width,
        cuts,
        item=facts,
        item_id=facts.item_id,
        group_id=f"rundown:desk:{facts.item_id}",
        type_scale=type_scale,
    )


def more(
    style: Style,
    plan: EditorialPlan,
    desk: DeskPlan,
    *,
    width: int,
    cuts: Mapping[str, Cut],
    type_scale: TypeScale | None = None,
) -> list[Item]:
    """The desk's own `source, n more` lines: the rows the digest was too small to list.

    The plan keeps one entry per source and desk (DK0391's handoff), so a desk names only its
    own remaining items, and the end panel no longer has to name them all again.
    """
    items: list[Item] = []
    for entry in plan.rundown_more:
        if entry.desk_id != desk.desk_id or entry.count <= 0:
            continue
        items.append(
            block_item(
                style,
                "rundown-more",
                {"source.name": entry.source_name, "source.count": str(entry.count)},
                width,
                cuts,
                type_scale=type_scale,
            )
        )
    return items


#: The sort key an event with no date takes: after every event that states one.
_NO_DATE = datetime.max.replace(tzinfo=UTC)
