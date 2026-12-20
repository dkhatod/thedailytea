"""The book chooses a desk's page composition from the row's candidates and the night's offers.

A desk row states **candidate page compositions** (`contracts/desk_records.py::DeskComposition`):
each names the procedure that draws it, the typed facts it needs, the count band it holds and a
preference. The material offers what the night actually holds. One procedure here picks the
composition that prints, and every other candidate states why it did not.

ADR-0114 §2 is the law: "Among candidates whose needs hold and whose shape fits, it takes the
highest preference … Every choice states `{kind: form, code: chosen | needs_unmet | recent,
params}`." This module is that chooser for a *desk's page*; `contracts/form_route.py::RungSpec`
is the same law for a route's *bands*, and `flow/composition.py` is its chooser.

Nothing here names a desk, a section, a source or a composition. The three reason codes are the
whole vocabulary, and the colophon reads them to tell the reader how the page was made.
"""

from __future__ import annotations

from collections.abc import Mapping
from dataclasses import dataclass, field

from app.curated.contracts.common import Reason
from app.curated.contracts.desk_records import DeskComposition, DeskRecord
from app.curated.contracts.editorial import DeskPlan
from app.curated.contracts.facts import Entry, ItemFacts
from app.curated.contracts.form_route import FormPredicate, passes_predicate, resolve_fact
from app.curated.contracts.style import Style

#: The composition a desk page prints, chosen, and every candidate's own account of itself.
CHOSEN = "page.composition"
NEEDS_UNMET = "composition.needs_unmet"
COUNT_UNMET = "composition.count_unmet"


@dataclass(frozen=True)
class Offers:
    """What the night holds for one desk: the material every candidate is asked about.

    ADR-0121 item 1: the material offers. A candidate's `needs` are predicates over these
    same typed facts, so the offer and the ask are one vocabulary and nothing is measured
    twice. `items` is the desk's own count — the band ADR-0114 §3 counts, in the desk's own
    order, which is also the order a form deals its tape in.
    """

    desk: str = ""
    items: tuple[ItemFacts, ...] = field(default_factory=tuple)
    entries: tuple[Entry, ...] = field(default_factory=tuple)
    directed: bool = True
    """Whether the night names a form direction for this desk (a plate needs one)."""

    @property
    def count(self) -> int:
        """How many items the desk holds: a count band's own number."""
        return len(self.items)

    @property
    def pictures(self) -> int:
        """How many of those items state a picture at all, of any size."""
        return sum(1 for one in self.items if one.picture is not None)


def offers_of(
    desk: DeskPlan,
    facts: Mapping[str, ItemFacts],
    style: Style | None = None,
    *,
    directed: bool = True,
) -> Offers:
    """The material one desk offers tonight, in the desk's own order."""
    items = tuple(facts[one] for one in desk.item_ids if one in facts)
    entries = tuple(entry for item in items for entry in item.entries)
    return Offers(desk=desk.desk_id, items=items, entries=entries, directed=directed)


def candidates(record: DeskRecord) -> list[DeskComposition]:
    """The row's candidate compositions, in the row's own order.

    A row that states `compositions` states them all. A row that states only `feature` /
    `wall` states those two, as the one-candidate case — ADR-0114's own rule for
    `RungSpec.form` ("The old single `form` is the one-candidate case; existing styles do not
    change"), so a style written before this row existed prints the paper it always printed.
    """
    if record.compositions:
        return list(record.compositions)
    shorthand: list[DeskComposition] = []
    if record.feature is not None:
        shorthand.append(
            DeskComposition(
                name="feature",
                form="feature",
                pages=pages_of(record.feature),
                feature=record.feature,
                preference=0,
            )
        )
    if record.wall is not None:
        shorthand.append(
            DeskComposition(
                name="wall",
                form="wall",
                pages=pages_of(record.wall),
                wall=record.wall,
                preference=0,
            )
        )
    return shorthand


def pages_of(spec: object) -> int:
    """The pages one composition asks for: its drawing row's `pages`, one when it states none."""
    return max(1, int(getattr(spec, "pages", 1) or 1))


def page_budget(record: DeskRecord) -> int:
    """The desk's page budget: its row's `page_cap`, one when it states none."""
    return max(1, record.page_cap or 1)


def chosen_compositions(
    record: DeskRecord, offers: Offers
) -> tuple[list[DeskComposition], list[Reason]]:
    """The compositions this desk's pages print, best first, and why each other did not print.

    The rule, once: a candidate whose needs the night does not hold is refused with the fact it
    measured; a candidate outside its count band is refused with its own two numbers; the rest
    are ranked by `preference` (a tie keeps the row's own order, so the row states its ranking)
    and returned in that order. `flow/desk_forms.py` deals them onto the pages the desk's
    `page_cap` pays for and states which one the budget could not reach — the chooser chooses,
    the placer places, and neither asks the other's question.

    Nothing here raises: a desk whose every candidate is refused is a desk that keeps the pages
    the pour gave it, and the paper says so — one desk never fails a paper.
    """
    every = candidates(record)
    if not every:
        return [], []
    reasons: list[Reason] = []
    fitting: list[DeskComposition] = []
    for one in every:
        unmet = _unmet(one, offers)
        if unmet is not None:
            reasons.append(unmet)
            continue
        fitting.append(one)
    if not fitting:
        return [], reasons
    ranked = sorted(fitting, key=lambda row: row.preference, reverse=True)
    for page, one in enumerate(ranked, start=1):
        reasons.append(
            Reason(
                kind="layout",
                code=CHOSEN,
                params={
                    "desk": offers.desk,
                    "name": one.name,
                    "form": one.form,
                    "rank": page,
                    "pages": one.pages,
                    "preference": one.preference,
                    "items": offers.count,
                    "pictures": offers.pictures,
                    "candidates": len(every),
                },
            )
        )
    return ranked, reasons


def _unmet(one: DeskComposition, offers: Offers) -> Reason | None:
    """The one reason a candidate cannot print here, or None when every ask is answered."""
    if one.max_items is not None and offers.count > one.max_items:
        return _count(one, offers, "above")
    if offers.count < one.min_items:
        return _count(one, offers, "below")
    for predicate in one.needs:
        if not _holds(predicate, offers):
            value = (
                offers.directed
                if predicate.path == "plan.form_direction"
                else resolve_fact(predicate.path, list(offers.items), list(offers.entries))
            )
            return Reason(
                kind="limit",
                code=NEEDS_UNMET,
                params={
                    "desk": offers.desk,
                    "name": one.name,
                    "path": predicate.path,
                    "op": predicate.op,
                    "wanted": _scalar(predicate.value),
                    "measured": _scalar(_first(value)),
                },
            )
    return None


def _holds(predicate: FormPredicate, offers: Offers) -> bool:
    """Whether the night answers one need: any of the desk's own items may hold the fact.

    ADR-0114's needs ask what the material offers ("art depth, a mask at print resolution, a
    native title"), and a desk's material is a set of items: a page needs ONE row that states
    the fact, never that the desk's first item is the one that does. A path that reads the
    edition rather than an item is asked once, with the whole set, so a plan-level fact still
    answers.
    """
    if predicate.path == "plan.form_direction":
        return passes_predicate(predicate, offers.directed)
    if not offers.items:
        return passes_predicate(predicate, resolve_fact(predicate.path, [], []))
    return any(
        passes_predicate(predicate, resolve_fact(predicate.path, [one], list(one.entries)))
        for one in offers.items
    )


def _count(one: DeskComposition, offers: Offers, edge: str) -> Reason:
    return Reason(
        kind="limit",
        code=COUNT_UNMET,
        params={
            "desk": offers.desk,
            "name": one.name,
            "edge": edge,
            "count": offers.count,
            "min_items": one.min_items,
            "max_items": one.max_items if one.max_items is not None else -1,
        },
    )


def _first(value: object) -> object:
    """The value a reason reports: the first of a resolved list, the value itself otherwise."""
    if isinstance(value, list | tuple):
        return next((one for one in value if one is not None), None)
    return value


def _scalar(value: object) -> str | int | float | bool:
    """A reason param: a scalar, or the word for absence. `None` is never a param."""
    return value if isinstance(value, str | int | float | bool) else "absent"
