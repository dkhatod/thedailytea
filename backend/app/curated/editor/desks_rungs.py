"""The claim ladder's specificity, rung names and order over style records (ADR-0100 §2)."""

from __future__ import annotations

from app.curated.contracts.desk_records import DeskRecord
from app.curated.contracts.form_route import FormPredicate

_RUNG_ORDER = {"facts.source_plugin": 0, "facts.outlet": 1, "facts.topics": 2, "facts.shape": 3}
_OTHER_RUNG = 2
_KIND_RUNG = 5
_LENGTH_RUNG = 4


def specificity(predicate: FormPredicate, row: DeskRecord) -> int:
    """The ladder step a matched claim sits on, most specific first."""
    if row.length_min_minutes is not None:
        return _LENGTH_RUNG
    if predicate.path == "facts.kind":
        return _KIND_RUNG
    return _RUNG_ORDER.get(predicate.path, _OTHER_RUNG)


def outranks(
    first: tuple[DeskRecord, FormPredicate], second: tuple[DeskRecord, FormPredicate]
) -> bool:
    """Whether the first claim would have beaten the second on the ladder."""

    def key(one: tuple[DeskRecord, FormPredicate]) -> tuple[int, int, int]:
        row, predicate = one
        return (specificity(predicate, row), -row.priority, row.position)

    return key(first) < key(second)
