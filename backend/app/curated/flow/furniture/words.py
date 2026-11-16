"""The words the furniture pages print: the edition's own, and an item's.

Page kit §4 fixes every one of them: the cover's date line, the two counts, the three
computed facts, and a row of Coming up. Nothing here computes a page number: `refs` does
that, and these words only say how it reads.
"""

from __future__ import annotations

from collections.abc import Mapping, Sequence

from app.curated.contracts.common import Reason
from app.curated.contracts.editorial import EditorialPlan, Extent
from app.curated.contracts.facts import ItemFacts
from app.curated.contracts.style import Style

from ..errors import FlowError

#: The three computed facts the end panel prints, and the label the style gives each.
NUMBER_KEYS = ("longest", "shortest", "in_all")


def edition_words(
    style: Style, plan: EditorialPlan, facts: Mapping[str, ItemFacts] | None = None
) -> dict[str, str]:
    """The words the cover, the contents and the end panel print about the edition (§4).

    `facts` is only needed for a rundown edition, whose plan states no extent of its own (see
    `extent_of`).
    """
    labels = style.labels
    extent = extent_of(plan, facts)
    minutes = [
        f"{value} {labels.get(f'extent.{name}', name)}"
        for name, value in (
            ("read", extent.read),
            ("watch", extent.watch),
            ("listen", extent.listen),
        )
        if value > 0
    ]
    statement = labels.get("end.statement", "").format(
        features=plan.counts.features, rundown=count(style, plan.counts.rundown)
    )
    if plan.lead is None:
        # A rundown edition (the owner's decision, 16 November): no lead, no features, every
        # item in the rundown. Its cover is the masthead, this statement and the minutes.
        statement = labels.get("end.statement.rundown", statement).format(items=len(pool(plan)))
    return {
        "paper.name": labels.get("paper.name", style.name),
        "edition.date": plan.date.isoformat(),
        "edition.label": plan.label,
        "reader.name": plan.inputs.reader_name,
        "edition.statement": statement,
        "edition.items": str(len(pool(plan))),
        "edition.minutes": "   ".join(minutes),
        "rundown.count": count(style, plan.counts.rundown),
        "rundown.more": labels.get("rundown.more", "{n} more items").replace(
            "{n}", str(plan.counts.rundown)
        ),
        "rundown.page": "",
        "rundown.groups": "",
    }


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


def number_words(plan: EditorialPlan, facts: Mapping[str, ItemFacts]) -> dict[str, str]:
    """The end panel's three computed facts, from the whole pool (§5, "the numbers")."""
    counted = [facts[item_id] for item_id in pool(plan) if item_id in facts]
    timed = [item for item in counted if item.length is not None]
    if not timed:
        return {f"numbers.{key}": "" for key in NUMBER_KEYS}
    longest = max(timed, key=_minutes_of)
    shortest = min(timed, key=_minutes_of)
    # "In all" is the edition's own extent in minutes, the same numbers the cover prints
    # with their labels (page kit §5: `31 to read, 71 to watch, ...`), never a count of items.
    extent = extent_of(plan, facts)
    # The owner's rule of 15 November: a zero cell is not printed, exactly as the cover
    # omits a zero from its minutes line. The critic reads the same rule, so a new cell here
    # is a change in `critic/reading.py::computed_numbers` too.
    cells = [
        (extent.read, "to read"),
        (extent.watch, "to watch"),
        (extent.listen, "to listen"),
        (len(plan.coming_up), "coming up"),
    ]
    return {
        "numbers.longest": f"{longest.title}, {_minutes(longest)}",
        "numbers.shortest": f"{shortest.title}, {_minutes(shortest)}",
        "numbers.in_all": ", ".join(f"{value} {what}" for value, what in cells if value > 0),
    }


def extent_of(plan: EditorialPlan, facts: Mapping[str, ItemFacts] | None = None) -> Extent:
    """The edition's own size in minutes: the plan's, or the pool's for a rundown edition.

    A rundown edition has no features, so its plan states three zeros and both the cover's
    minutes line and the end panel's `In all` printed nothing. The minutes are in the pool, so
    they are counted in the plan's own rundown groups (page kit §5, "from the whole pool").
    The plan should state this itself; until it does, this is the one place the fallback lives.
    """
    if (
        plan.lead is None
        and facts is not None
        and not any((plan.extent.read, plan.extent.watch, plan.extent.listen))
    ):
        counted = {
            group.group_id: sum(
                _minutes_of(facts[item_id]) if item_id in facts else 0 for item_id in group.item_ids
            )
            for group in plan.rundown
        }
        return Extent(
            read=counted.get("read", 0),
            watch=counted.get("watch", 0),
            listen=counted.get("listen", 0),
        )
    return plan.extent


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
    """`N items` in the paper's own words (§4)."""
    key = "rundown.one" if n == 1 else "rundown.count"
    return style.labels.get(key, "{n} items").replace("{n}", str(n))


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
    return f"{item.length.value} min" if item.length else ""


def titles(facts: Mapping[str, ItemFacts], item_ids: Sequence[str]) -> list[str]:
    """The titles the plan names, in its order, for a page that lists a run of items."""
    return [fact(facts, item_id).title for item_id in item_ids]
