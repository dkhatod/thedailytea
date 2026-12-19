"""Decide what the back page names, and say why once per unit.

The front owns its cap and records the count in the ledger; the fitter owns the room it
had; the plan owns the reading order. This module reads those decisions and makes one
immutable set: the strongest leftovers that fit the back page, a few per source, grouped
by desk in edition order. It prints nothing and holds no state, so the same plan, ledger
and set of printed ids always give the same set.

Nothing disappears without a reason. A selected item states `more.to_more` and why (the
front's cap, the desk's spill, the fitter); an item the back did not take states
`more.curated_out` and the rule that left it out. No page prints a count of the rest
(owner decision 9): the set is the only thing ever counted.
"""

from __future__ import annotations

from collections.abc import Mapping, Sequence
from dataclasses import dataclass, replace
from types import MappingProxyType

from app.curated.contracts.common import Reason
from app.curated.contracts.editorial import ALSO_PRINT_LIMIT, EditorialPlan, Ledger, LedgerNumber
from app.curated.contracts.facts import ItemFacts, source_display_name
from app.curated.contracts.minutes import BACK_MATTER_SECTIONS
from app.curated.contracts.page_plan import Page
from app.curated.contracts.style import Style

from .keyed import Keyed
from .more_cuts import CutRow
from .more_cuts import by_item as cuts_by_item
from .more_cuts import rows as cut_rows
from .printed import PrintedIds
from .source_lines import batch_words

#: How many rows of one source the back may print. A back page is a choice, not one feed's
#: archive: four rows say what a source has, and a fifth pushes another desk out of the page.
PER_SOURCE_CAP = 4

#: How many rows one A4 page of the back holds. The editor's set is bounded by it, so every
#: front's "+N more" is exact before a page is measured. A day over the budget continues on
#: a second page rather than dropping a row (owner Q2); the phone always may.
ROWS_ONE_PAGE = 34

#: The most sources one desk may open on the back: a desk of twenty feeds would print a wall
#: of kickers and no titles. The strongest sources, by their strongest item, survive.
SOURCES_PER_DESK = 5

#: Owner decisions 7 and 45: until a Ranking shape exists, a source with this many
#: unprinted, title-only items is ONE keyed line, never a column of that feed's titles.
#: The key is the source's own printed name or id; no title is read to decide this. WHICH
#: sources group is the source's own declaration (`ItemFacts.group_rows`), never its name.
GROUP_MIN_TITLES = 5


@dataclass(frozen=True)
class MoreEntry:
    """One item the back page names: its desk, its source, its own words and its decision."""

    item_id: str
    desk_id: str
    source_id: str
    title: str
    source: str
    length: Keyed
    reason: Reason


@dataclass(frozen=True)
class MoreEntries:
    """The set the back page prints, with every decision that made it."""

    entries: tuple[MoreEntry, ...] = ()
    reasons: tuple[Reason, ...] = ()
    counts: tuple[LedgerNumber, ...] = ()

    @property
    def item_ids(self) -> tuple[str, ...]:
        return tuple(entry.item_id for entry in self.entries)

    def is_empty(self) -> bool:
        return not self.entries

    def by_desk(self) -> dict[str, tuple[MoreEntry, ...]]:
        """The rows of each desk, in edition order, then source, then strength."""
        out: dict[str, list[MoreEntry]] = {}
        for entry in self.entries:
            out.setdefault(entry.desk_id, []).append(entry)
        return {desk_id: tuple(rows) for desk_id, rows in out.items()}

    def continuations(self, ids: Sequence[str]) -> list[Reason]:
        """The `article.cut` reasons of the given rows: a continuation says so on its own page."""
        return [
            e.reason for e in self.entries if e.reason.code == "article.cut" and e.item_id in ids
        ]

    def for_desk(self, desk_id: str) -> int:
        """How many rows the back prints for one desk: what its front's "+N more" counts."""
        return sum(1 for entry in self.entries if entry.desk_id == desk_id)


@dataclass(frozen=True)
class _Held:
    """One candidate: the reason it is owed and where it stands in the plan's order."""

    item_id: str
    desk_id: str
    rank: int
    why: str


def collect_more(
    plan: EditorialPlan,
    facts: Mapping[str, ItemFacts],
    ledger: Ledger,
    *,
    printed: frozenset[str] | set[str],
    spilled: Mapping[str, LedgerNumber] | None = None,
    frame_id: str = "a4",
    style: Style | None = None,
    stories: Sequence[object] = (),
    rows: int = ROWS_ONE_PAGE,
    bodies: frozenset[str] | set[str] = frozenset(),
) -> MoreEntries:
    """The back page's set: the strongest leftovers, a page's worth, four per source.

    `spilled` is what Fronts returned from its front after the pour; `printed` is what the
    body primitives actually carry. A ledger `desk.<id>.left` count is the older authority
    for the same debt, and a number whose `item_ids` no longer name an item cannot put that
    item on the page. `rows` is the budget: the set never exceeds it in all, so one front's
    "+N more in More" is exact before the back page is measured.
    """
    del frame_id, stories  # the collector knows no pixels and no shapes; it names items
    # A story the paper cut is not a leftover: it printed, and More names its continuation
    # once (rulings D128/D130). The continuations stand first, because the paper promised
    # them on the story's own last line; they are held before any other candidate.
    cut_of = cuts_by_item(cut_rows(plan, ledger, style, bodies))
    held = [
        *(_Held(row.item_id, row.desk_id, row.rank, row.why) for row in cut_of.values()),
        *_held(
            ledger,
            spilled or {},
            printed,
            _desk_of(plan),
            _pool(plan),
            committed=_committed(plan),
        ),
    ]
    if not held:
        return MoreEntries()
    present = [candidate for candidate in held if candidate.item_id in facts]
    missing = [
        Reason(kind="editor", code="more.fact_missing", params={"item": candidate.item_id})
        for candidate in held
        if candidate.item_id not in facts
    ]
    if not present:
        return MoreEntries(reasons=tuple(missing))
    by_source = _by_source(facts, present)
    label_of = {
        source_id: source_display_name(facts[rows[0].item_id]) or ""
        for source_id, rows in by_source.items()
    }
    budgets = _budget(held=list(present), rows=rows)
    selected: list[MoreEntry] = []
    left_out: list[Reason] = []
    for desk_id in _desks(plan, present):
        chosen, refused = _choose(
            plan,
            facts,
            by_source,
            label_of,
            desk_id,
            budget=budgets.pop(desk_id, 0),
            style=style,
            cut_of=cut_of,
        )
        selected.extend(chosen)
        left_out.extend(refused)
    selected.sort(key=lambda entry: _reading_order(plan, by_source, entry))
    original_reasons = tuple(entry.reason for entry in selected)
    selected, folds = _fold_lines(selected, facts, style)
    selected = [
        entry
        for entry in selected
        if entry.reason.code != "more.grouped_source"
        or any(
            other.source_id == entry.source_id
            and other.desk_id == entry.desk_id
            and other.reason.code != "more.grouped_source"
            for other in selected
        )
    ]
    counts = _counts(selected, ledger)
    # F3: a row whose facts state no length prints no invented minutes. The reason names
    # the source and the item, so the colophon can say why the right column is a dash.
    unstated = [
        Reason(
            kind="editor",
            code=(
                "more.length_unprintable"
                if facts[entry.item_id].length is not None
                else "more.length_unstated"
            ),
            params={
                "item": entry.item_id,
                "source": entry.source,
                "desk": entry.desk_id,
            },
        )
        for entry in selected
        if not entry.length
    ]
    carried = [
        plan.rundown_reasons[item_id]
        for item_id in dict.fromkeys(one for entry in selected for one in _line_ids(entry))
        if item_id in plan.rundown_reasons
    ]
    return MoreEntries(
        entries=tuple(selected),
        reasons=(*missing, *original_reasons, *carried, *folds, *unstated, *left_out),
        counts=tuple(counts.values()),
    )


def more_line(pages: Sequence[Page], ledger: Ledger, desk_id: str) -> str:
    """The closing line a front prints for its desk: "+1 more in More, p. 9".

    One source of truth: the ledger key `more.desk.<id>` that the back page wrote, whose
    `item_ids` are exactly the rows that page prints. The page number is found by section,
    never counted twice. A desk whose items all printed has no key and prints no line.
    """
    number = ledger.numbers.get(f"more.desk.{desk_id}")
    page = next((one.n for one in pages if one.section in BACK_MATTER_SECTIONS), 0)
    if number is None or not page:
        return ""
    return f"+{int(number.value)} more in More, p. {page}"


def ledger_with(ledger: Ledger, additions: Sequence[LedgerNumber]) -> Ledger:
    """A new ledger with the numbers a late page prints, never a replacement of one.

    Fronts may already have merged its spill counts when this runs; a key it owns is
    kept as it is. This is an additive copy, so no caller sees a mutated ledger.
    """
    new = {
        number.key: number
        for number in additions
        if number.key != ledger.sitting.key and number.key not in ledger.numbers
    }
    return ledger.model_copy(update={"numbers": {**ledger.numbers, **new}}) if new else ledger


def printed_ids(*pages: object) -> frozenset[str]:
    """Every item the pages really print, so More never repeats it.

    A cover or contents list is an index: the item it names must still print in a row or a
    feature, and the critic counts only those. The front's own `page:` rows do print an
    item, so they count here even though the critic reads them by their feature list.
    """
    return PrintedIds.of_pages(pages).ids


def spilled_from(sections: Sequence[object]) -> Mapping[str, LedgerNumber]:
    """Read each front's count once, after its spread is composed.

    Fronts owns the count and the key. This reader asks the page compositor for it once
    and returns a read-only copy, so a trial page or a second caller cannot change what
    the edition states. A front that does not yet answer contributes nothing.
    """
    # When Fronts lands, its helper is the one reader of its own contract. Import by name
    # so this base revision (which has no such helper) still type-checks.
    from importlib import import_module

    reader = getattr(import_module("app.curated.flow.section_types"), "spilled_counts", None)
    if reader is not None:
        return reader(sections)
    out: dict[str, LedgerNumber] = {}
    for section in sections:
        read = getattr(getattr(section, "pages", None), "spilled", None)
        if callable(read):
            out.update(read())
    return MappingProxyType(out)


def _choose(
    plan: EditorialPlan,
    facts: Mapping[str, ItemFacts],
    by_source: Mapping[str, list[_Held]],
    label_of: Mapping[str, str],
    desk_id: str,
    *,
    budget: int,
    style: Style | None,
    cut_of: Mapping[str, CutRow] | None = None,
) -> tuple[list[MoreEntry], list[Reason]]:
    """One desk's rows: its sources in turn, four at most from each, inside its share.

    Round-robin by source is the mockup's own grammar (one source four rows, the next four):
    a reader sees which feeds this desk keeps, never one feed's archive.
    """
    # The row's own construction lives in `more_row` (one row, one reason): imported here so
    # that module can name `MoreEntry` without a cycle at import time.
    from .more_row import row as more_row

    mine = sorted(
        (
            candidate
            for rows in by_source.values()
            for candidate in rows
            if candidate.desk_id == desk_id
        ),
        key=lambda candidate: candidate.rank,
    )
    if not mine:
        return [], []
    sources = list(dict.fromkeys(facts[one.item_id].source_id for one in mine))[:SOURCES_PER_DESK]
    queues = {
        source: [one for one in mine if facts[one.item_id].source_id == source]
        for source in sources
    }
    grouped = {
        source
        for source in sources
        if len(queues[source]) >= GROUP_MIN_TITLES and facts[queues[source][0].item_id].group_rows
    }
    chosen: list[MoreEntry] = []
    per_source: dict[str, int] = {}
    for source in sources:
        if source not in grouped:
            continue
        if len(chosen) >= budget:
            break
        candidate = queues[source].pop(0)
        chosen.append(
            more_row(
                plan,
                facts[candidate.item_id],
                item_id=candidate.item_id,
                desk_id=candidate.desk_id,
                rank=candidate.rank,
                why=candidate.why,
                source=label_of[source],
                style=style,
                count=len(queues[source]) + 1,
                cut=(cut_of or {}).get(candidate.item_id),
            )
        )
        per_source[source] = 1
    while len(chosen) < budget:
        took = False
        for source in sources:
            if (
                source in grouped
                or per_source.get(source, 0) >= PER_SOURCE_CAP
                or not queues[source]
            ):
                continue
            candidate = queues[source].pop(0)
            chosen.append(
                more_row(
                    plan,
                    facts[candidate.item_id],
                    item_id=candidate.item_id,
                    desk_id=candidate.desk_id,
                    rank=candidate.rank,
                    why=candidate.why,
                    source=label_of[source],
                    style=style,
                    cut=(cut_of or {}).get(candidate.item_id),
                )
            )
            per_source[source] = per_source.get(source, 0) + 1
            took = True
            if len(chosen) >= budget:
                break
        if not took:
            break
    chosen_ids = {entry.item_id for entry in chosen}
    refused = [
        Reason(
            kind="editor",
            code="more.curated_out",
            params={
                "item": candidate.item_id,
                "desk": desk_id,
                "source": label_of.get(facts[candidate.item_id].source_id, ""),
                "source_id": facts[candidate.item_id].source_id,
                "rank": candidate.rank,
                "cause": (
                    "grouped"
                    if facts[candidate.item_id].source_id in grouped
                    else _cause(facts[candidate.item_id].source_id, sources, per_source)
                ),
            },
        )
        for candidate in mine
        if candidate.item_id not in chosen_ids
    ]
    return chosen, refused


def _line_ids(entry: MoreEntry) -> tuple[str, ...]:
    """Every item one printed line stands for, after a fold."""
    stated = entry.reason.params.get("item_ids")
    if isinstance(stated, str) and stated:
        return tuple(stated.split(","))
    return (entry.item_id,)


def _fold_lines(
    selected: list[MoreEntry], facts: Mapping[str, ItemFacts], style: Style | None
) -> tuple[list[MoreEntry], list[Reason]]:
    """One printed line for one episode run or one repeated title.

    The collector owns this decision: counts downstream read the lines that really print.
    Both folded ids stay in the reason params and in the ledger count, so nothing silently
    disappears. A source group keeps its own name and is never folded across sources.
    """
    if style is None:
        return selected, []
    out: list[MoreEntry] = []
    reasons: list[Reason] = []
    for entry in selected:
        item = facts.get(entry.item_id)
        previous = out[-1] if out else None
        previous_item = facts.get(previous.item_id) if previous else None
        if (
            previous is not None
            and previous_item is not None
            and item is not None
            and previous.reason.code == entry.reason.code == "more.to_more"
            and previous.source_id == entry.source_id
            and item.series_id
            and item.series_id == previous_item.series_id
            and item.episode is not None
            and previous_item.episode is not None
        ):
            first, last = sorted((item.episode, previous_item.episode))
            ids = _line_ids(previous) + _line_ids(entry)
            reason = Reason(
                kind="editor",
                code="more.batch_line",
                params={
                    "item": entry.item_id,
                    "item_ids": ",".join(ids),
                    "count": len(ids),
                    "desk": entry.desk_id,
                    "source": entry.source,
                    "series": item.series or previous_item.series or "",
                    "first": first,
                    "last": last,
                },
            )
            out[-1] = replace(
                previous,
                title=batch_words(style, item.series or previous_item.series or "", first, last),
                length=Keyed("", previous.length.numbers + entry.length.numbers),
                reason=reason,
            )
            reasons.append(reason)
            continue
        if (
            previous is not None
            and previous.title == entry.title
            and previous.source_id == entry.source_id
            and previous.reason.code == "more.to_more"
            and entry.reason.code == "more.to_more"
        ):
            ids = _line_ids(previous) + _line_ids(entry)
            word = style.labels["more.duplicate"]
            reason = Reason(
                kind="editor",
                code="more.duplicate_title",
                params={
                    "item": entry.item_id,
                    "item_ids": ",".join(ids),
                    "count": len(ids),
                    "desk": entry.desk_id,
                    "source": entry.source,
                },
            )
            out[-1] = replace(
                previous,
                title=word.format(title=previous.title, count=len(ids)),
                length=Keyed("", previous.length.numbers + entry.length.numbers),
                reason=reason,
            )
            reasons.append(reason)
            continue
        out.append(entry)
    return out, reasons


def _cause(source: str, sources: Sequence[str], per_source: Mapping[str, int]) -> str:
    """The rule that left an item out, in one word: the source, the desk's sources, the page."""
    if source not in sources:
        return "over_sources"
    if per_source.get(source, 0) >= PER_SOURCE_CAP:
        return "over_source"
    return "over_page"


def _committed(plan: EditorialPlan) -> list[str]:
    """The story members the edition placed under a principal: they print once, so More
    holds them before the optional remainder the ledger offers."""
    return [
        line.item_id
        for feature in plan.features
        for line in (feature.also or ())[:ALSO_PRINT_LIMIT]
    ]


def _held(
    ledger: Ledger,
    spilled: Mapping[str, LedgerNumber],
    printed: frozenset[str] | set[str],
    desk_of: Mapping[str, str],
    pool: Sequence[str],
    *,
    committed: Sequence[str] = (),
) -> list[_Held]:
    """Every plan item the composed paper did not print, in the plan's own reading order."""
    owed: dict[str, _Held] = {}
    # A story member the edition commits to (its principal's ALSO line is its one place) is
    # held first: an optional capped remainder must never take its row on the back page.
    for item_id in committed:
        if item_id in printed or item_id in owed:
            continue
        owed[item_id] = _Held(item_id, desk_of.get(item_id, ""), len(owed), "held_by_fitter")
    # The ledger's own `item_ids` are the desk's ranked order (best first): that is the
    # strength the editor already stated, so it is the rank the back chooses by.
    for desk_id, numbers in _groups(ledger, spilled).items():
        for number in numbers:
            why = "capped_by_front" if number.key.endswith(".spilled") else "spilled_by_desk"
            for item_id in number.item_ids:
                if item_id in printed or item_id in owed:
                    continue
                owed[item_id] = _Held(item_id, desk_of.get(item_id, desk_id), len(owed), why)
    # A fitter can hold a plan item without any ledger count. It is still owed a row, after
    # everything the counts state, in the plan's own reading order.
    for item_id in pool:
        if item_id in printed or item_id in owed:
            continue
        owed[item_id] = _Held(item_id, desk_of.get(item_id, ""), len(owed), "held_by_fitter")
    return sorted(owed.values(), key=lambda candidate: candidate.rank)


def _budget(held: Sequence[_Held], rows: int) -> dict[str, int]:
    """How many rows each desk gets: its share of the page, one at least, never all of it.

    Water-filling on `held / (given + 1)`: the desk with the most unserved material takes the
    next row, so a desk of a hundred leftovers cannot crowd out a desk of six.
    """
    counts: dict[str, int] = {}
    for candidate in held:
        counts[candidate.desk_id] = counts.get(candidate.desk_id, 0) + 1
    given = dict.fromkeys(counts, 0)
    cap = {
        desk_id: min(total, PER_SOURCE_CAP * SOURCES_PER_DESK) for desk_id, total in counts.items()
    }
    for _ in range(rows):
        open_desks = [desk_id for desk_id in counts if given[desk_id] < cap[desk_id]]
        if not open_desks:
            break
        best = max(
            open_desks,
            key=lambda desk_id: (
                counts[desk_id] / (given[desk_id] + 1),
                -list(counts).index(desk_id),
            ),
        )
        given[best] += 1
    return given


def _reading_order(
    plan: EditorialPlan,
    by_source: Mapping[str, list[_Held]],
    entry: MoreEntry,
) -> tuple[int, int, int]:
    """Desk in edition order, then source by its strongest item, then strength.

    The round-robin decides which rows the back takes; this decides where they print, so a
    source opens once with its rows under it instead of a kicker between every title.
    """
    first = min((one.rank for one in by_source.get(entry.source_id, ())), default=0)
    rank = int(entry.reason.params.get("rank", 0))
    desk = _desk_rank(plan, entry.desk_id) if entry.desk_id else 0
    return (desk, first, rank)


def _desk_rank(plan: EditorialPlan, desk_id: str) -> int:
    ids = [desk.desk_id for desk in plan.desks]
    return ids.index(desk_id) if desk_id in ids else len(ids)


def _by_source(facts: Mapping[str, ItemFacts], held: Sequence[_Held]) -> dict[str, list[_Held]]:
    out: dict[str, list[_Held]] = {}
    for candidate in held:
        out.setdefault(facts[candidate.item_id].source_id, []).append(candidate)
    return out


def _desks(plan: EditorialPlan, held: Sequence[_Held]) -> list[str]:
    """The desks that hold something, in edition order; an unowned item gets its own turn."""
    order = [desk.desk_id for desk in plan.desks]
    out = [desk_id for desk_id in order if any(one.desk_id == desk_id for one in held)]
    out.extend(
        desk_id for desk_id in dict.fromkeys(one.desk_id for one in held) if desk_id not in order
    )
    return out


def _counts(selected: Sequence[MoreEntry], ledger: Ledger) -> dict[str, LedgerNumber]:
    """Counts of printed numbered lines; grouped notes still carry every item id."""
    sitting = int(ledger.sitting.value)

    def number(key: str, value: int, item_ids: tuple[str, ...]) -> LedgerNumber:
        return LedgerNumber(
            key=key,
            value=float(value),
            unit="items",
            sitting_minutes=sitting,
            item_ids=item_ids,
            destination="More",
        )

    numbered = [entry for entry in selected if entry.reason.code != "more.grouped_source"]
    desks: dict[str, tuple[int, list[str]]] = {}
    for entry in selected:
        count, ids = desks.get(entry.desk_id, (0, []))
        ids.extend(_line_ids(entry))
        desks[entry.desk_id] = (
            count + (1 if entry.reason.code != "more.grouped_source" else 0),
            ids,
        )
    out = {
        f"more.desk.{desk_id}": number(f"more.desk.{desk_id}", count, tuple(ids))
        for desk_id, (count, ids) in desks.items()
    }
    out["more.items"] = number(
        "more.items",
        len(numbered),
        tuple(one for entry in selected for one in _line_ids(entry)),
    )
    out["more.sources"] = number("more.sources", len({entry.source_id for entry in numbered}), ())
    out["more.desks"] = number("more.desks", len({entry.desk_id for entry in numbered}), ())
    return out


def _desk_of(plan: EditorialPlan) -> dict[str, str]:
    """The editor's routing for every item, not just the ones a desk printed.

    A desk plan carries the items it printed; the editor's reasons carry the routing of
    the whole pool. Reading only `desk.item_ids` leaves a held item with no desk, so a
    real day's More rows grouped under an empty head (the DESKS probe: 34 of 34).
    """
    routed = {
        item_id: str(reason.params["desk"])
        for item_id, reason in plan.desk_reasons.items()
        if isinstance(reason.params.get("desk"), str) and reason.params["desk"]
    }
    for desk in plan.desks:
        for item_id in desk.item_ids:
            routed.setdefault(item_id, desk.desk_id)
    return routed


def _groups(ledger: Ledger, spilled: Mapping[str, LedgerNumber]) -> dict[str, list[LedgerNumber]]:
    """The desk counts that point here, capped fronts first, in ledger key order."""
    out: dict[str, list[LedgerNumber]] = {}
    numbers = {**ledger.numbers, **spilled}
    for key in sorted(numbers):
        number = numbers[key]
        if not key.startswith("desk.") or number.destination != "More" or not number.item_ids:
            continue
        desk_id = key.split(".", 2)[1]
        out.setdefault(desk_id, []).append(number)
    return out


def unprinted_pool(plan: EditorialPlan) -> list[str]:
    """Every item the plan placed, in More's own reading order: the band's source pool (D172).

    This is the one authority for "what More would list": `_pool` already states it for the back
    page, and a band reading a second list would drift from it.
    """
    return _pool(plan)


def _pool(plan: EditorialPlan) -> list[str]:
    """The plan's own reading order, without the critic's rules or a new contract field."""
    order = [
        *plan.order,
        *(item for pairing in plan.pairings for item in pairing.item_ids),
        # A story's ALSO members are another story's words: a reading page prints none
        # (D59), so they are held here like a pairing and print in More unless a page
        # (the cover) already printed them (`printed_ids`).
        *(line.item_id for feature in plan.features for line in feature.also or ()),
        *(item for group in plan.rundown for item in group.item_ids),
        # Coming-up items are announced at More's foot, not listed as leftovers twice.
        *(item for desk in plan.desks for item in desk.item_ids),
    ]
    return list(dict.fromkeys(order))
