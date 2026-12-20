"""Decide what the back page names, and say why once per unit.

Every eligible item the paper did not print is owed one More row. The collector reads the
plan, the ledger and the pages' printed set, and names every leftover individually: no cap,
no fold, no grouped representative, no omission code. It prints nothing and holds no state.
"""

from __future__ import annotations

from collections.abc import Mapping, Sequence
from dataclasses import dataclass, replace
from types import MappingProxyType

from app.curated.contracts.common import Reason
from app.curated.contracts.editorial import EditorialPlan, Ledger, LedgerNumber
from app.curated.contracts.facts import ItemFacts, source_display_name
from app.curated.contracts.minutes import BACK_MATTER_SECTIONS
from app.curated.contracts.page_plan import Page
from app.curated.contracts.style import Style

from .band_rows import unprinted_pool as unprinted_pool
from .keyed import Keyed
from .more_cuts import by_item as cuts_by_item
from .more_cuts import rows as cut_rows
from .more_held import Held as _Held
from .more_held import committed as _committed
from .more_held import held as _held
from .printed import PrintedIds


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
    bodies: frozenset[str] | set[str] = frozenset(),
) -> MoreEntries:
    """Every leftover item, once each, in the plan's reading order."""
    del frame_id, stories
    from .more_row import row as more_row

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
    cut_numbers = _cut_numbers(plan)
    selected: list[MoreEntry] = []
    for desk_id in _desks(plan, present):
        mine = sorted(
            (candidate for candidate in present if candidate.desk_id == desk_id),
            key=lambda candidate: candidate.rank,
        )
        for candidate in mine:
            item = facts[candidate.item_id]
            selected.append(
                more_row(
                    plan,
                    item,
                    item_id=candidate.item_id,
                    desk_id=candidate.desk_id,
                    rank=candidate.rank,
                    why=candidate.why,
                    source=label_of.get(item.source_id, ""),
                    style=style,
                    cut=cut_of.get(candidate.item_id),
                    cut_numbers=cut_numbers,
                )
            )
    first_of = {source: min(one.rank for one in rows) for source, rows in by_source.items()}
    desk_rank = {desk.desk_id: index for index, desk in enumerate(plan.desks)}
    selected.sort(
        key=lambda entry: (
            desk_rank.get(entry.desk_id, len(desk_rank)) if entry.desk_id else 0,
            first_of.get(entry.source_id, 0),
            int(entry.reason.params.get("rank", 0)),
        )
    )
    selected, duplicate_reasons = _discriminate(selected, facts)
    original_reasons = tuple(entry.reason for entry in selected)
    counts = _counts(selected, ledger)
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
        for item_id in dict.fromkeys(entry.item_id for entry in selected)
        if item_id in plan.rundown_reasons
    ]
    return MoreEntries(
        entries=tuple(selected),
        reasons=(*missing, *duplicate_reasons, *original_reasons, *carried, *unstated),
        counts=tuple(counts.values()),
    )


def _cut_numbers(plan: EditorialPlan) -> dict[str, LedgerNumber]:
    found: dict[str, LedgerNumber] = {}
    repeated: set[str] = set()
    prefix = "item."
    for key, number in plan.ledger.numbers.items():
        if not (key.startswith(prefix) and ".cut." in key and key.endswith(".printed")):
            continue
        item_id = key[len(prefix) :].split(".cut.", 1)[0]
        if item_id in found:
            repeated.add(item_id)
        else:
            found[item_id] = number
    for item_id in repeated:
        found.pop(item_id, None)
    return found


def _discriminator(item: ItemFacts) -> str:
    if item.episode is not None:
        return f"Ep {item.episode}" + (f" of {item.of}" if item.of is not None else "")
    if item.when is not None:
        return item.when.at.date().isoformat()
    if item.series:
        return item.series
    return ""


def _discriminate(
    selected: list[MoreEntry], facts: Mapping[str, ItemFacts]
) -> tuple[list[MoreEntry], tuple[Reason, ...]]:
    groups: dict[tuple[str, str], list[int]] = {}
    for index, entry in enumerate(selected):
        groups.setdefault((entry.source_id, entry.title), []).append(index)
    out = list(selected)
    reasons: list[Reason] = []
    for indices in groups.values():
        if len(indices) < 2:
            continue
        for index in indices:
            entry = out[index]
            item = facts[entry.item_id]
            marker = _discriminator(item)
            if marker and marker.lower() not in entry.title.lower():
                out[index] = replace(entry, title=f"{marker} · {entry.title}")
            elif not marker:
                reasons.append(
                    Reason(
                        kind="editor",
                        code="more.fact_missing",
                        params={"item": entry.item_id, "field": "discriminator"},
                    )
                )
    return out, tuple(reasons)


def more_line(pages: Sequence[Page], ledger: Ledger, desk_id: str) -> str:
    """The closing line a front prints for its desk: "+1 more in More, p. 9"."""
    number = ledger.numbers.get(f"more.desk.{desk_id}")
    page = next((one.n for one in pages if one.section in BACK_MATTER_SECTIONS), 0)
    if number is None or not page:
        return ""
    return f"+{int(number.value)} more in More, p. {page}"


def ledger_with(ledger: Ledger, additions: Sequence[LedgerNumber]) -> Ledger:
    """A new ledger with the numbers a late page prints, never a replacement of one."""
    new = {
        number.key: number
        for number in additions
        if number.key != ledger.sitting.key and number.key not in ledger.numbers
    }
    return ledger.model_copy(update={"numbers": {**ledger.numbers, **new}}) if new else ledger


def printed_ids(*pages: object) -> frozenset[str]:
    """Every item the pages really print, so More never repeats it."""
    return PrintedIds.of_pages(pages).ids


def spilled_from(sections: Sequence[object]) -> Mapping[str, LedgerNumber]:
    """Read each front's count once, after its spread is composed."""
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


def _by_source(facts: Mapping[str, ItemFacts], held: Sequence[_Held]) -> dict[str, list[_Held]]:
    out: dict[str, list[_Held]] = {}
    for candidate in held:
        out.setdefault(facts[candidate.item_id].source_id, []).append(candidate)
    return out


def _desks(plan: EditorialPlan, held: Sequence[_Held]) -> list[str]:
    order = [desk.desk_id for desk in plan.desks]
    out = [desk_id for desk_id in order if any(one.desk_id == desk_id for one in held)]
    out.extend(
        desk_id for desk_id in dict.fromkeys(one.desk_id for one in held) if desk_id not in order
    )
    return out


def _counts(selected: Sequence[MoreEntry], ledger: Ledger) -> dict[str, LedgerNumber]:
    """Counts of printed numbered lines, one per item."""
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

    desks: dict[str, list[str]] = {}
    for entry in selected:
        desks.setdefault(entry.desk_id, []).append(entry.item_id)
    out = {
        f"more.desk.{desk_id}": number(f"more.desk.{desk_id}", len(ids), tuple(ids))
        for desk_id, ids in desks.items()
    }
    out["more.items"] = number(
        "more.items",
        len(selected),
        tuple(entry.item_id for entry in selected),
    )
    out["more.sources"] = number("more.sources", len({entry.source_id for entry in selected}), ())
    out["more.desks"] = number("more.desks", len({entry.desk_id for entry in selected}), ())
    return out


def _desk_of(plan: EditorialPlan) -> dict[str, str]:
    """The editor's routing for every item, not just the ones a desk printed."""
    routed = {}
    for item_id, reason in plan.desk_reasons.items():
        desk = reason.params.get("into") if reason.code == "desk.hidden" else None
        if not isinstance(desk, str) or not desk:
            desk = reason.params.get("desk")
        if isinstance(desk, str) and desk:
            routed[item_id] = desk
    for desk in plan.desks:
        for item_id in desk.item_ids:
            routed.setdefault(item_id, desk.desk_id)
    return routed


def _pool(plan: EditorialPlan) -> list[str]:
    """The plan's own reading order."""
    order = [
        *plan.order,
        *(item for pairing in plan.pairings for item in pairing.item_ids),
        *(line.item_id for feature in plan.features for line in feature.also or ()),
        *(item for group in plan.rundown for item in group.item_ids),
        *(item for desk in plan.desks for item in desk.item_ids),
        *(
            item
            for item, reason in plan.desk_reasons.items()
            if reason.code != "desk.hidden" or reason.params.get("into")
        ),
    ]
    return list(dict.fromkeys(order))
