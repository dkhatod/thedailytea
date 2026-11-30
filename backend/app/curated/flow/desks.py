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
from dataclasses import replace
from datetime import UTC, date, datetime

from app.curated.contracts.editorial import DeskPlan, EditorialPlan, Ledger, format_minutes
from app.curated.contracts.facts import ItemFacts, has_still
from app.curated.contracts.style import Style, TypeScale
from app.curated.typeset import Cut

from .blocks import Part, Slots
from .columns import Item
from .errors import FlowError
from .fits import fit_words
from .keyed import Keyed
from .pieces import block_item, gap, item_words
from .row import row as make_row
from .source_lines import merged_more_entries, printed_source_name

#: The one column a desk's rows print in, as the rundown's block does (§5): a row is a line
#: of words with a count or a time at its right, and a frame column would wrap it.
DESK_BLOCK_PX = 520

#: The named arrangements a department may print in (DK0404). A department composes the
#: arrangement that fits today's material and the judge scores best; the name is data, the
#: blocks are the style's, and `arrange.py` does the choosing.
WATCH_HERO = "hero_rows"
WATCH_GRID = "grid_rows"
NEWS_BAND = "brief_band"
NEWS_COLUMNS = "brief_columns"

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


def reading_minutes(ledger: Ledger | None, desk_id: str, fallback: float) -> float | int:
    """The settled minutes a reading desk prints, from its ledger key.

    The old sum of the source's stated lengths made a desk's head disagree with
    both the sitting and the item lines; the ledger's printed cost is the only
    authority now (ADR amendment 10 §1).
    """
    key = f"desk.{desk_id}.printed"
    return ledger.number(key).value if ledger is not None and key in ledger.numbers else fallback


def desk_pages(plan: EditorialPlan, pages: Mapping[str, int]) -> dict[str, int] | None:
    """The page each desk starts on, or None when the plan has no desks.

    A desk whose items print nowhere has no page, and the contents gives it its one line
    instead (DK0382). The cover's index and the contents read this one mapping.
    """
    if not plan.desks:
        return None
    out: dict[str, int] = {}
    for desk in plan.desks:
        page = desk_page(desk, pages)
        if page is not None:
            out[desk.desk_id] = page
    return out


def desk_page(desk: DeskPlan, pages: Mapping[str, int]) -> int | None:
    """The page a desk starts on: the first page any of its items prints on.

    One answer for both readers: the contents page's desk row and the cover's desk digest
    (`furniture/rows.py`) print this number. It is the minimum over the desk's items, not
    its first item's page — the live day's News desk holds the lead at page 3 but not first
    in `item_ids`, and reading `item_ids[0]` printed page 7 beside the contents' page 3.
    """
    found = [pages[item_id] for item_id in desk.item_ids if item_id in pages]
    return min(found) if found else None


def detail(
    style: Style,
    desk: DeskPlan,
    count: int,
    *,
    facts: Mapping[str, ItemFacts] | None = None,
    ids: Sequence[str] = (),
    ledger: Ledger | None = None,
) -> Keyed:
    """The desk's line about itself: how many items, and what the sitting gave it.

    Watching, Listening and the agenda format spend page room, not reading minutes (DK0391's
    handoff), so only a reading desk states minutes here. With a ledger, the held,
    printed and left numbers are all read from keys, and the words carry those keys.
    """
    key = f"desk.{desk.desk_id}.held"
    if ledger is not None and key in ledger.numbers:
        count = int(ledger.number(key).value)
    left_key = f"desk.{desk.desk_id}.left"
    left = (
        int(ledger.number(left_key).value)
        if ledger is not None and left_key in ledger.numbers
        else None
    )
    raw_minutes = reading_minutes(ledger, desk.desk_id, desk.given_minutes)
    minutes = format_minutes(raw_minutes) if raw_minutes is not None else ""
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
    # One of a thing takes the style's own singular (`desk.detail.briefs.one`): a paper that
    # says "1 stories" is the kind of mistake a reader stops at.
    if count == 1:
        key = f"{key}.one"
        default = default.replace("{n} ", "one ", 1) if "{n} " in default else default
    template = _label(style, key, default)
    # AD cover3 auto-reject (24 Nov): a desk with no printed minutes printed `· min`, a
    # unit with no value. Drop the whole segment here, the one owner of this row's text.
    if not minutes:
        template = template.replace(" · {minutes} min", "")
    text = (
        template.replace("{n}", str(count))
        .replace("{minutes}", minutes)
        # More's own count is added after the back page is cut (More5's restated_details):
        # one phrase, one owner, so the template states the slot and this pass empties it.
        .replace("{in_more}", "")
    )
    numbers: list[str] = [f"desk.{desk.desk_id}.held"]
    if desk.format in ("feature", "briefing"):
        numbers.append(f"desk.{desk.desk_id}.printed")
    if left is not None:
        numbers.append(f"desk.{desk.desk_id}.left")
    keys = [ledger.numbers[key] for key in numbers if ledger and key in ledger.numbers]
    return Keyed(text, tuple(keys))


def empty_line(style: Style, desk: DeskPlan) -> str:
    """What the contents says for a desk that prints no page: its structured reason, in words."""
    reason = desk.empty or "no_new_items"
    return _label(style, f"desk.empty.{reason}", "Nothing new today")


#: The section opener replaced the divider page (the owner's decision, 16 November 2026,
#: plan §8.0): a section opens small, at the top of the page where it starts.


def opener(
    style: Style,
    desk: DeskPlan,
    facts: Mapping[str, ItemFacts],
    ids: Sequence[str],
    *,
    count: int,
    width: int,
    cuts: Mapping[str, Cut],
    type_scale: TypeScale | None = None,
    ledger: Ledger | None = None,
) -> tuple[Part, ...]:
    """A section's opener: today's count and the minutes it spends, under the running head.

    The name prints once, in the running head (`flow.book._section_name` reads the desk from
    this part's group): §15 rule 1 puts the section's line at the top of the page *beside*
    the running head, so the line states the count and the minutes and does not name the
    section a second time. The style's `desk-head` block is the same head without a body
    under it; the desk name is left empty on purpose.
    """
    item = block_item(
        style,
        "desk-head",
        {
            "desk.name": "",
            "desk.detail": detail(style, desk, count, facts=facts, ids=ids, ledger=ledger),
        },
        width,
        cuts,
        type_scale=type_scale,
        group_id=f"desk:{desk.desk_id}",
    )
    return tuple(_stamped(part, desk, 0) for part in item.parts)


def _stamped(part: Part, desk: DeskPlan, y: int) -> Part:
    """One part of a section opener, moved down the page and named by its desk.

    An opener is a head, not a column item, so the writer reads the group from the part
    itself (a head names no item): the group is what the running head and the checker read.
    """
    return replace(part, y_px=part.y_px + y, group_id=f"desk:{desk.desk_id}")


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
            items.append(_row(style, block, facts[item_id], width, cuts, type_scale, desk.desk_id))
    return items


def pictures_in(facts: Mapping[str, ItemFacts], ids: Sequence[str]) -> tuple[list[str], list[str]]:
    """The items with a picture to draw, and those without: a row for the ones without.

    A watch cell is a still: an item whose facts state no picture cannot fill one, and a box
    drawn empty is the defect the owner named. Those items print as rows instead.
    """
    drawn = [one for one in ids if one in facts and has_still(facts[one])]
    bare = [one for one in ids if one not in drawn]
    return drawn, bare


#: How many cells a row holds, by department: a briefing is 2 across, a watch grid 3, a
#: digest 2 (mixed.html page 3, the owner's make-up rule of 16 November 2026).
ROWS_ACROSS: dict[str, int] = {"briefing": 2, "watch_grid": 3, "digest": 2}


def cell_widths(content_px: int, across: int, gutter_px: int) -> list[int]:
    """The widths a row's cells take: equal shares of the content, a gutter between them."""
    share = (content_px - gutter_px * (across - 1)) // max(across, 1)
    return [share] * across


def paced_rows(
    style: Style,
    facts: Mapping[str, ItemFacts],
    ids: Sequence[str],
    *,
    content_px: int,
    across: int,
    cuts: Mapping[str, Cut],
    type_scale: TypeScale | None = None,
    desk_id: str = "",
    group_id: str = "row",
) -> list[Item]:
    """Items laid out in rows of `across` cells, poured as one unit a row (DK0404).

    The row is the unit the pour places: its cells share a title box, a brief box and a foot,
    so a row is level whatever its titles are. An odd last item takes the whole row with its
    picture — a row is never half empty.
    """
    gutter = style.tokens.spacing_px[2]
    widths = cell_widths(content_px, across, gutter)
    out: list[Item] = []
    for start in range(0, len(ids), across):
        chunk = [one for one in ids[start : start + across] if one in facts]
        if not chunk:
            continue
        out.append(
            make_row(
                style,
                cuts,
                facts,
                chunk,
                widths,
                gutter_px=gutter,
                type_scale=type_scale,
                picture=len(chunk) == 1,
                group_id=f"row:{desk_id}:{group_id}:{start // across}",
                desk_id=desk_id,
            )
        )
    return out


#: `has_still` lives in the contract layer beside `can_dominate` (`contracts.facts`), so every
#: consumer asks one rule and none states its own; it is imported above with the other facts,
#: and the name stays here for the flow's own callers.


def watch_arrangement(
    style: Style,
    facts: Mapping[str, ItemFacts],
    ids: Sequence[str],
    *,
    arrangement: str,
    width: int,
    cuts: Mapping[str, Cut],
    type_scale: TypeScale | None = None,
    desk_id: str = "",
) -> list[Item]:
    """A watching department in one of its two arrangements (DK0404, from mixed.html).

    `hero_rows`: one hero still across the page, its thumbs in the columns under it, and a
    line for every item that states no picture. `grid_rows`: the thumbs alone, then the lines.
    Both end in rows, so a department with nothing to show still prints its day.
    """
    drawn, bare = pictures_in(facts, ids)
    out: list[Item] = []
    if arrangement == WATCH_HERO and drawn:
        out.append(_row(style, "watch-hero", facts[drawn[0]], width, cuts, type_scale, desk_id))
        drawn = drawn[1:]
    for item_id in drawn:
        out.append(_row(style, "watch-thumb", facts[item_id], width, cuts, type_scale, desk_id))
    for item_id in bare:
        out.append(_row(style, "rundown-row", facts[item_id], width, cuts, type_scale, desk_id))
    return out


def format_items(
    style: Style,
    desk: DeskPlan,
    facts: Mapping[str, ItemFacts],
    groups: Sequence[tuple[str, Sequence[str]]],
    ids: Sequence[str],
    *,
    width: int,
    cuts: Mapping[str, Cut],
    type_scale: TypeScale | None = None,
) -> list[Item]:
    """Every item a desk owns, printed in the desk's format, in the plan's own order.

    A desk that is a briefing, a watch grid or a digest prints its features as rows too: they
    are the day's items, and a row is how that format says an item. `groups` gives the order
    (the rundown's groups, narrowed to this desk); `ids` names the items the groups do not
    (a feature whose group the rundown did not list) and they follow, in plan order.
    """
    block = FORMAT_ROW.get(desk.format)
    if block is None:
        raise FlowError(f"the desk `{desk.desk_id}` has no format `{desk.format}`")
    if block not in style.blocks:
        raise FlowError(f"the style has no `{block}` block for the {desk.format} format")
    if desk.format == "agenda":
        return _agenda(style, facts, groups, width=width, cuts=cuts, type_scale=type_scale)
    out: list[Item] = []
    head_block = FORMAT_GROUP[desk.format]
    seen: set[str] = set()
    for group_label, group_ids in groups:
        present = [one for one in group_ids if one in facts and one not in seen]
        if not present:
            continue
        if out:
            out.append(gap(GROUP_GAP_PX))
        if head_block is not None:
            out.append(
                _group_head(style, head_block, group_label, len(present), width, cuts, type_scale)
            )
        out.extend(
            _row(style, block, facts[one], width, cuts, type_scale, desk.desk_id) for one in present
        )
        seen.update(present)
    rest = [one for one in ids if one not in seen and one in facts]
    for item_id in rest:
        out.append(_row(style, block, facts[item_id], width, cuts, type_scale, desk.desk_id))
    return out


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


#: How many lines a tile's title may take: a grid cell is a picture and a line or two, and a
#: longer title runs into its neighbour and past the page (the owner's decision, 16 November).
TILE_TITLE_LINES = 2


def _row(
    style: Style,
    block: str,
    facts: ItemFacts,
    width: int,
    cuts: Mapping[str, Cut],
    type_scale: TypeScale | None,
    desk_id: str = "",
) -> Item:
    """One item of a desk's rows, in its format's block, wrapped to the column it prints in.

    A desk's rows are the rundown's rows, split per desk (DK0391's handoff), so they carry the
    `rundown` group: a page, the critic and `once` count them the same way as the rundown's.
    """
    values = item_words(style, facts)
    item = block_item(
        style,
        block,
        values,
        width,
        cuts,
        item=facts,
        item_id=facts.item_id,
        group_id=f"rundown:desk:{desk_id}:{facts.item_id}",
        type_scale=type_scale,
    )
    if block not in ("watch-grid-cell", "watch-thumb") or _lines(item) <= TILE_TITLE_LINES:
        return item
    return _cut_title(style, block, values, facts, width, cuts, type_scale, desk_id)


def _lines(item: Item) -> int:
    """The most lines any one text of an item takes: a title that wraps past its ceiling."""
    return max((len(part.lines) for part in item.parts if part.type == "text"), default=0)


def _cut_title(
    style: Style,
    block: str,
    values: Slots,
    facts: ItemFacts,
    width: int,
    cuts: Mapping[str, Cut],
    type_scale: TypeScale | None,
    desk_id: str,
) -> Item:
    """A tile whose title is cut to its line ceiling and closed with an ellipsis.

    The paper never drops a word it could print, but a grid cell is a fixed shape: the title
    keeps as many words as the cell holds on `TILE_TITLE_LINES` lines and states the cut, so
    the reader sees one tile, not two overlapping ones.
    """

    def render(written: str) -> Item:
        return block_item(
            style,
            block,
            {**values, "item.title": written},
            width,
            cuts,
            item=facts,
            item_id=facts.item_id,
            group_id=f"rundown:desk:{desk_id}:{facts.item_id}",
            type_scale=type_scale,
        )

    return fit_words(
        render, str(values["item.title"]), lambda item: _lines(item) <= TILE_TITLE_LINES
    )


def more(
    style: Style,
    plan: EditorialPlan,
    desk: DeskPlan,
    facts: Mapping[str, ItemFacts],
    *,
    width: int,
    cuts: Mapping[str, Cut],
    type_scale: TypeScale | None = None,
) -> list[Item]:
    """A desk's own `source, n more` tail rows: none. The end panel names the rest.

    The lines are true and the owner wanted them once, but a department's page printed six of
    them in a row: `YouTube BBCNews …, 15 more`, `AniList ista3d …, 2 more`, two columns of
    source names and no story. On the live day they led page 16 and filled 330 px of pages 11-12
    (the shot DK0406 would not show the owner). One line names the desk's largest tail; the end
    panel still prints every source where a list belongs (`flow/furniture/end.py`).
    """
    own = [
        entry
        for entry in merged_more_entries(plan.rundown_more, facts)
        if entry.desk_id == desk.desk_id and entry.count > 0
    ]
    if not own:
        return []
    biggest = max(own, key=lambda entry: entry.count)
    name = printed_source_name(biggest, facts)
    if name is None:
        return []
    values = {"source.name": name, "source.count": str(biggest.count)}
    return [fitted(style, "rundown-more", values, "source.name", width, cuts, type_scale)]


def fitted(
    style: Style,
    block: str,
    values: Slots,
    key: str,
    width: int,
    cuts: Mapping[str, Cut],
    type_scale: TypeScale | None,
) -> Item:
    """A block whose value is shortened until no line draws past the box it stands in.

    A remainder line names a source and a count in one line: a long name draws past the
    paper's edge (177 px of ink in a 171 px box, the phone frame). The name keeps its words
    until the line fits, and states the cut with an ellipsis.
    """
    words = str(values[key]).split()
    best: Item | None = None
    while words:
        item = block_item(
            style,
            block,
            {**values, key: " ".join([*words, "…"])},
            width,
            cuts,
            type_scale=type_scale,
        )
        # The ink, not the box: a word that is wider than the column draws past it even
        # though the part's box is the column's width (DK0401 round 8, the phone's 177 px).
        ink = max(
            (line.width_px for part in item.parts for line in part.lines),
            default=0,
        )
        if ink <= width:
            best = item
            break
        words.pop()
    return (
        best
        if best is not None
        else block_item(style, block, {**values, key: "…"}, width, cuts, type_scale=type_scale)
    )


#: The sort key an event with no date takes: after every event that states one.
_NO_DATE = datetime.max.replace(tzinfo=UTC)
