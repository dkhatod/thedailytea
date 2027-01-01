"""Accepted coverage: the item cells a shape emitted, and the one step rule that accepts them."""

from __future__ import annotations

from collections.abc import Sequence
from dataclasses import dataclass, field

from app.curated.contracts.common import Reason
from app.curated.contracts.facts import ItemFacts
from app.curated.contracts.page_plan import Primitive

from .shape_result import ShapeResult


@dataclass
class CoverageSink:
    """What a board's negotiated cells actually emitted on one shape render."""

    reported: bool = False
    accepted: list[str] = field(default_factory=list)
    refused: list[Reason] = field(default_factory=list)


def emitted_items(primitives: Sequence[Primitive]) -> tuple[str, ...]:
    """Item ids an ordinary shape actually represented, in first emitted order."""
    seen: set[str] = set()
    out: list[str] = []
    for part in primitives:
        if part.item_id and part.type != "rule" and part.item_id not in seen:
            seen.add(part.item_id)
            out.append(part.item_id)
    return tuple(out)


def accepted_step(
    shape: ShapeResult, remaining: Sequence[ItemFacts]
) -> tuple[tuple[str, ...], Reason | None]:
    """The accepted ids and refusal for one replacement step, or the first shape refusal."""
    if shape.refused is not None:
        return (), shape.refused
    if shape.coverage_refused is not None:
        return (), shape.coverage_refused
    return shape.accepted, step_refusal(shape.accepted, [one.item_id for one in remaining])


def step_refusal(accepted: Sequence[str], remaining: Sequence[str]) -> Reason | None:
    """The reason a successful replacement step is refused, or None when it is valid.

    A step must name at least one item and only items still eligible, once each, so it
    always makes progress and never invents or repeats a cell identity.
    """
    known = set(remaining)
    if not accepted:
        return _unplaced(remaining[0] if remaining else "desk", "no_progress")
    seen: set[str] = set()
    for item_id in accepted:
        if item_id not in known:
            return _unplaced(item_id, "foreign")
        if item_id in seen:
            return _unplaced(item_id, "duplicate")
        seen.add(item_id)
    return None


def _unplaced(item: str, why: str) -> Reason:
    return Reason(kind="layout", code="shape.unplaced", params={"item": item, "why": why})
