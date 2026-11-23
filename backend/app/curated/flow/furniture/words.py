"""The words the furniture pages print: the edition's own, and an item's.

Page kit §4 fixes every one of them: the cover's date line, the two counts, the three
computed facts, and a row of Coming up. Nothing here computes a page number: `refs` does
that, and these words only say how it reads.
"""

from __future__ import annotations

from collections.abc import Mapping, Sequence
from datetime import date

from app.curated.contracts.common import Reason
from app.curated.contracts.editorial import (
    EditorialPlan,
    LedgerNumber,
    format_minutes,
    spelled_extent,
    spelled_minutes,
)
from app.curated.contracts.facts import ItemFacts
from app.curated.contracts.style import Style

from ..errors import FlowError
from ..keyed import Keyed, joined, keyed
from .desk_contents import quiet, quiet_sentence

#: The word before the cover's desk counts when the style states none (`cover.desks`).
DEFAULT_DESK_LABEL = "Desks"

#: The three computed facts the end panel prints, and the label the style gives each.
NUMBER_KEYS = ("longest", "shortest", "in_all")

#: The statement a day with no rundown rows prints. A zero cell is not printed (the owner's
#: rule of 15 November), and the style's own `end.statement` names the rundown it does not
#: have, so a day without rows says what it does print. The style may state
#: `end.statement.norundown` and say it in the paper's words. The count phrase carries its own
#: noun, so a singular count reads `1 feature` (ADR §8: counts agree in number).
NO_RUNDOWN_STATEMENT = "{features}."

#: How long a sitting is, in minutes, by the preset's band: the editor's own numbers (the
#: owner's 5, 20 and 60, `editor.constants.SITTING_MINUTES`). A plan without a ledger still
#: reads the band here; a real edition reads the sitting from its own ledger, so the printed
#: number can be bound to a key (brief rule 7).
SITTING_MINUTES: Mapping[str, int] = {"short": 5, "medium": 20, "long": 60}


def long_date(day: date) -> str:
    """The cover's date line as the paper writes it: `Friday 13 November 2026`, never ISO.

    The editor prints the same form without the year (`editor.signals.printed_date`); the
    cover names the year because it is the day's own front page.
    """
    return f"{day.strftime('%A')} {day.day} {day.strftime('%B')} {day.year}"


def sitting_words(plan: EditorialPlan) -> str | Keyed:
    """The cover's masthead line: the minutes the paper holds, in the paper's words.

    The owner's 23 November ruling (ADR a10 §6d): the line is spelled, states reading time
    only, and rounds to the whole minute. It reads `edition.read`, not the sitting budget,
    and carries that key so the critic can compare the spelled words with the value.
    Without a ledger (a hand-built probe) it spells the preset's band as it did before.
    """
    number = plan.ledger.numbers.get("edition.read") if plan.ledger else None
    name = plan.inputs.reader_name.strip()
    tail = f"for {name}" if name else "today"
    if number is not None:
        # The footer uses `format_minutes` for this key. A value it prints as nothing is no
        # masthead claim at all (a watch day is not an empty day), and a fraction is spelled
        # exactly, so the two places never state different numbers (Judge1 a).
        if not format_minutes(number.value):
            return Keyed("")
        return keyed(number, f"{spelled_extent(number.value).capitalize()} {tail}")
    minutes = SITTING_MINUTES.get(plan.inputs.preset.time)
    if minutes is None:
        return ""
    return f"{spelled_minutes(minutes).capitalize()} {tail}"


def section_of(style: Style, plan: EditorialPlan, item_id: str) -> str:
    """The reading section an item belongs to: its desk, else its rundown group, else none.

    The same mapping a body page's running head uses (`flow.book._section_name` reads it for
    a page's first feature): a paper that prints desks names the desk, and a paper without
    them names the group the item was read for. The cover's lead label prints it beside the
    lead's page.
    """
    for desk in plan.desks:
        if item_id in desk.item_ids:
            return desk.name
    for group in plan.rundown:
        if item_id in group.features or item_id in group.item_ids:
            return style.labels.get(f"sections.{group.group_id}", group.group_id)
    return ""


def cover_words(style: Style, plan: EditorialPlan) -> dict[str, str | Keyed]:
    """The cover's edition words, plus the paper's own counts and its one furniture line.

    A desk paper's `edition.items` is empty (the desks hold the items), so the count is the
    edition's own material and never left blank. The sections cover prints its desks as ONE
    furniture line: each *active* desk once with its held count, and the quiet desks folded
    into the contents' one quiet sentence (`desk_contents.quiet_sentence`), because a count of
    nothing is an inventory row and the owner's law is to index the active day (18 November).

    Every figure in the line states the ledger key it read (`edition.items`, and each desk's
    `desk.<id>.held`), so the critic compares the words with the number (ADR §1).
    """
    words: dict[str, str | Keyed] = dict(edition_words(style, plan))
    # Only the cover carries the number with its key; the other pages that read
    # `edition_words` print no masthead, so they keep plain words.
    words["edition.sitting"] = sitting_words(plan)
    items = len(plan.features) + sum(len(group.item_ids) for group in plan.rundown)
    if not words.get("edition.items"):
        words["edition.items"] = str(items)
    if plan.desks:
        head = style.labels.get("cover.desks", DEFAULT_DESK_LABEL)
        active: list[Keyed] = []
        for desk in plan.desks:
            if quiet(desk):
                continue
            number = _key(plan, f"desk.{desk.desk_id}.held")
            held = int(number.value) if number is not None else len(desk.item_ids)
            active.append(keyed(number, f"{desk.name} {held}"))
        folding = quiet_sentence(style, plan)
        text = f"{head}  " + " · ".join(str(one) for one in active) if active else ""
        if folding:
            text = f"{text} · {folding}" if text else folding
        numbers = tuple(number for one in active for number in one.numbers)
        words["edition.desks"] = Keyed(text, numbers)
    return words


def lead_words(
    style: Style,
    plan: EditorialPlan,
    lead: ItemFacts,
    pages: Mapping[str, int],
) -> dict[str, str | Keyed]:
    """The lead's words, with the label's section and page (§4, the cover lead's label).

    `item.page` carries the word (`page 6`), so a page the plan did not resolve prints no
    dangling `page`, and an unfilled slot prints nothing at all. The import is local so this
    module never exposes a second `item_words` (the furniture's one home is `pieces`).
    """
    from ..pieces import item_words

    page = pages.get(lead.item_id)
    return {
        **item_words(style, lead),
        "item.section": section_of(style, plan, lead.item_id),
        "item.page": f"page {page}" if page is not None else "",
    }


def edition_words(style: Style, plan: EditorialPlan) -> dict[str, str | Keyed]:
    """The words the cover, the contents and the end panel print about the edition (§4).

    Every count carries the ledger key it read (`edition.items`, `edition.features`,
    `edition.rundown`), and a singular count carries its singular noun (`1 feature`), because
    a printed figure and its words must agree with the ledger and with each other (ADR §1,
    §8).
    """
    labels = style.labels
    minutes = []
    for name in ("read", "watch", "listen"):
        value = extent_value(plan, name)
        text = format_minutes(value)
        if text:
            minutes.append(f"{text} {labels.get(f'extent.{name}', name)}")
    items = edition_items(style, plan)
    features = counted(
        style,
        plan.counts.features,
        "end.features",
        "end.features.one",
        "{n} feature" if plan.counts.features == 1 else "{n} features",
    )
    rundown = count(style, plan.counts.rundown)
    if plan.counts.rundown:
        statement = labels.get("end.statement", "{features}, {rundown} in the rundown.").format(
            features=features, rundown=rundown
        )
        statement_numbers = ("edition.features", "edition.rundown")
    else:
        statement = labels.get("end.statement.norundown", NO_RUNDOWN_STATEMENT).format(
            features=features
        )
        statement_numbers = ("edition.features",)
    if plan.lead is None:
        # A rundown edition (the owner's decision, 16 November): no lead, no features, every
        # item in the rundown. Its cover is the masthead, this statement and the minutes.
        statement = labels.get("end.statement.rundown", statement).format(items=str(items))
        statement_numbers = ("edition.items",)
    more = ""
    more_numbers: tuple[str, ...] = ()
    if plan.counts.rundown:
        more = counted(
            style,
            plan.counts.rundown,
            "rundown.more",
            "rundown.more.one",
            "{n} more item" if plan.counts.rundown == 1 else "{n} more items",
        )
        more_numbers = ("edition.rundown",)
    return {
        "paper.name": labels.get("paper.name", style.name),
        "edition.date": long_date(plan.date),
        "edition.sitting": str(sitting_words(plan)),
        "edition.label": plan.label,
        "reader.name": plan.inputs.reader_name,
        "edition.statement": keyed_words(plan, statement, statement_numbers),
        "edition.items": items,
        "edition.minutes": "   ".join(minutes),
        "rundown.count": rundown,
        # A zero cell is not printed (the owner's rule, 15 November): a day with no rundown
        # rows promises no more of them, so the cover's quiet tail prints no count at all.
        "rundown.more": keyed_words(plan, more, more_numbers),
        "rundown.page": "",
        "rundown.groups": "",
    }


def edition_items(style: Style, plan: EditorialPlan) -> Keyed:
    """The edition's count in its own words, read from the key the critic checks.

    The plan's pooled item list is a different quantity: on a desk day it holds one item
    while the ledger counts twelve. Printing the pool beside the ledger's key made the cover
    say `All 1 items` (Judge1 b). The noun now travels with the number so a single item reads
    `1 item` wherever the style uses this field (ADR §8).
    """
    number = _key(plan, "edition.items")
    value = int(number.value) if number is not None else len(pool(plan))
    text = counted(style, value, "edition.items", "edition.items.one", "{n} items")
    return Keyed(text, (number,) if number is not None else ())


def keyed_words(plan: EditorialPlan, text: str, keys: Sequence[str]) -> Keyed:
    """Words plus every ledger number they state, read from the plan's ledger."""
    ledger = plan.ledger
    if ledger is None or not text:
        return Keyed(text)
    numbers = tuple(ledger.numbers[key] for key in keys if key in ledger.numbers)
    return Keyed(text, numbers)


def _key(plan: EditorialPlan, key: str) -> LedgerNumber | None:
    ledger = plan.ledger
    return ledger.numbers.get(key) if ledger is not None else None


def extent_value(plan: EditorialPlan, name: str) -> float:
    """One extent figure, from its ledger key when the plan has one.

    `plan.extent` is the editor's own estimate; the ledger is the number the critic checks.
    Reading both, as the cover and footer once did, let the same figure print two values.
    """
    number = _key(plan, f"edition.{name}")
    return number.value if number is not None else float(getattr(plan.extent, name))


def previously_words(style: Style, item: ItemFacts, reasons: Sequence[Reason]) -> dict[str, str]:
    """What an episode says about its place in its series (§5, "previously").

    Two lines, both the style's words: `Episode 8 of 12` (`episode.of`) and `Part 7 printed
    Friday 6 November` (`episode.part`), the second from the continuity reason the editor
    made — the number and the date of the part this reader last printed. An item with no
    such reason prints no second line, and a block that prints an empty slot prints nothing
    at all, so the caller does not have to choose.
    """
    labels = style.labels
    part = next((reason for reason in reasons if reason.code == "continuity"), None)
    of = ""
    if item.episode is not None and item.of is not None:
        of = (
            labels.get("episode.of", "Episode {n} of {m}")
            .replace("{n}", str(item.episode))
            .replace("{m}", str(item.of))
        )
    printed = ""
    if part is not None:
        printed = (
            labels.get("episode.part", "Part {n} printed {date}")
            .replace("{n}", str(part.params.get("prev", "")))
            .replace("{date}", str(part.params.get("prev_date", "")))
        )
    return {"episode.of": of, "episode.part": printed}


def number_words(plan: EditorialPlan, facts: Mapping[str, ItemFacts]) -> dict[str, str | Keyed]:
    """The end panel's three computed facts, from the whole pool (§5, "the numbers").

    Each printed figure carries the ledger key it came from: the source length of the
    longest and shortest item, and the edition's own extents (ADR amendment 10 §1).
    """
    counted = [facts[item_id] for item_id in pool(plan) if item_id in facts]
    timed = [item for item in counted if item.length is not None]
    if not timed:
        return {f"numbers.{key}": Keyed("") for key in NUMBER_KEYS}
    longest = max(timed, key=_minutes_of)
    shortest = min(timed, key=_minutes_of)
    # "In all" is the edition's own extent in minutes, the same numbers the cover prints
    # with their labels (page kit §5: `31 to read, 71 to watch, ...`), never a count of items.
    # The owner's rule of 15 November: a zero cell is not printed, exactly as the cover
    # omits a zero from its minutes line. The critic reads the same rule, so a new cell here
    # is a change in `critic/reading.py::computed_numbers` too.
    cells = [
        (extent_value(plan, "read"), "to read"),
        (extent_value(plan, "watch"), "to watch"),
        (extent_value(plan, "listen"), "to listen"),
        (len(plan.coming_up), "coming up"),
    ]
    return {
        "numbers.longest": keyed(
            _number(plan, longest, "source"), f"{longest.title}, {_minutes(longest)}"
        ),
        "numbers.shortest": keyed(
            _number(plan, shortest, "source"), f"{shortest.title}, {_minutes(shortest)}"
        ),
        "numbers.in_all": _in_all(plan, cells),
    }


def _number(plan: EditorialPlan, item: ItemFacts, suffix: str) -> LedgerNumber | None:
    """One item's ledger key, or None when the plan carries no ledger."""
    ledger = plan.ledger
    if ledger is None:
        return None
    return ledger.numbers.get(f"item.{item.item_id}.{suffix}")


def _in_all(plan: EditorialPlan, cells: Sequence[tuple[float, str]]) -> Keyed:
    """`31 to read, 71 to watch, ...`, each minute cell keyed to the edition's extent."""
    keys = {"to read": "edition.read", "to watch": "edition.watch", "to listen": "edition.listen"}
    ledger = plan.ledger
    pieces: list[Keyed] = []
    for value, what in cells:
        if value <= 0:
            continue
        text = format_minutes(value) if what != "coming up" else str(value)
        if not text:
            continue
        key = keys.get(what)
        number = ledger.numbers.get(key) if ledger is not None and key else None
        pieces.append(keyed(number, f"{text} {what}"))
    return joined(pieces, ", ")


def pool(plan: EditorialPlan) -> list[str]:
    """Every item the edition prints, once, in the plan's own order (§5)."""
    order = [
        *plan.order,
        *(item for pairing in plan.pairings for item in pairing.item_ids),
        *(item for group in plan.rundown for item in group.item_ids),
        *plan.coming_up,
    ]
    seen: list[str] = []
    for item_id in order:
        if item_id not in seen:
            seen.append(item_id)
    return seen


def up_row(facts: Mapping[str, ItemFacts], item_id: str) -> str:
    """One Coming up row: its title, its creator and its date (§5)."""
    item = fact(facts, item_id)
    when = item.when.at.date().isoformat() if item.when else ""
    return "   ".join(part for part in (item.title, item.creator.name, when) if part)


def count(style: Style, n: int) -> str:
    """`N items` in the paper's own words, singular when it is one (§4, §8)."""
    return counted(style, n, "rundown.count", "rundown.one", "{n} item" if n == 1 else "{n} items")


def counted(style: Style, n: int, many_key: str, one_key: str, default: str) -> str:
    """A count and its noun, in the paper's own words, agreeing in number (ADR §8).

    A style states the plural sentence and, when it wants its own singular, the `.one`
    sentence; absent either, the caller's default carries `{n}` and the singular noun.
    """
    words = style.labels.get(one_key if n == 1 else many_key, default)
    return words.replace("{n}", str(n))


def group_label(style: Style, group_id: str) -> str:
    """A rundown group's name, in the paper's own words (§4)."""
    return style.labels.get(f"rundown.group.{group_id}", group_id)


def fact(facts: Mapping[str, ItemFacts], item_id: str) -> ItemFacts:
    """The fact the plan names, or a typed error: a plan never names an item that is absent."""
    if item_id not in facts:
        raise FlowError(f"the plan names `{item_id}` and no fact has it")
    return facts[item_id]


def _minutes_of(item: ItemFacts) -> int:
    return item.length.value if item.length else 0


def _minutes(item: ItemFacts) -> str:
    text = format_minutes(item.length.value) if item.length else ""
    return f"{text} min" if text else ""


def titles(facts: Mapping[str, ItemFacts], item_ids: Sequence[str]) -> list[str]:
    """The titles the plan names, in its order, for a page that lists a run of items."""
    return [fact(facts, item_id).title for item_id in item_ids]
