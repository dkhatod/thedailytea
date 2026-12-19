"""How many reads a desk opens with: the edition shape's numbers, and the reading room.

Owner, D150/D151: a desk's front is READS — its strongest features while the edition's page
budget allows — and the rest of the day's articles print as briefs. Every number this module
reads is style data (`pages.shapes`, the desk row's `page_cap`, its room); nothing here names a
desk, a count or a page.
"""

from __future__ import annotations

from collections.abc import Sequence

from app.curated.contracts.common import Reason
from app.curated.contracts.editorial import Feature
from app.curated.contracts.style import Style

from .desks import DeskPlan
from .section_types import Built


def read_allowance(style: Style, desk: DeskPlan, depth: str = "") -> int:
    """How many reads this desk may open with: the edition shape's own numbers (D150/D151).

    The shape is the reader's length (`preset.time`), and it states the page target and the read
    bounds for the PRINT frame — the frame the edition counts its pages on, `style.frames[0]`.
    Every frame reads the same numbers, so the phone opens the same reads as the sheet. One read
    costs at most its desk's `page_cap` pages and the rest of the paper takes about as many pages
    again, so the reads may take half the budget. A style that states no target lets the reading
    room decide alone.
    """
    shape = style.pages.shape(depth)
    frame = next(
        (one for one in shape.frames if one == style.frames[0].frame_id),
        next(iter(shape.frames), ""),
    )
    numbers = shape.frames.get(frame)
    if numbers is None:
        return 1
    row = style.desk_row(desk.desk_id)
    cap = max(1, (row.page_cap if row is not None and row.page_cap else 1))
    if numbers.page_target <= 0:
        return max(1, numbers.reads_max)
    affordable = numbers.page_target // (2 * cap)
    return max(numbers.reads_min, min(numbers.reads_max, affordable))


def _target(style: Style, depth: str) -> int:
    """The print frame's page target, for a reason's parameters."""
    shape = style.pages.shape(depth)
    numbers = shape.frames.get(style.frames[0].frame_id)
    return numbers.page_target if numbers is not None else 0


def _reading_room(state: Built, desk: DeskPlan) -> float:
    """The minutes this desk may spend on its reads: its room, from the edition's ledger."""
    reason = next(
        (one for one in desk.reasons if one.kind == "room" and one.code == "usual"),
        None,
    )
    usual = float(reason.params.get("usual", 0) if reason is not None else 0)
    if usual > 0:
        return usual
    ledger = state.plan.ledger
    if ledger is None:
        return 0.0
    numbers = ledger.numbers
    key = f"desk.{desk.desk_id}.room"
    return float(numbers[key].value) if key in numbers else 0.0


def _ledger_numbers(state: Built) -> dict[str, float]:
    """Each item's estimated printed minutes, from the ledger's own keys."""
    ledger = state.plan.ledger
    if ledger is None:
        return {}
    return {
        key: number.value
        for key, number in ledger.numbers.items()
        if key.startswith("item.") and key.endswith(".printed")
    }


def reading_front(state: Built, desk: DeskPlan, features: Sequence[Feature]) -> list[Feature]:
    """The desk's features that print as READS: the strongest that fit its room and the shape.

    A desk's front is reads and its list is briefs (owner, D149). How many is the edition shape's
    `reads` band (owner, D150), narrowed by the desk's own reading room from the ledger: a quiet day
    opens one read, a full day several, and the rest of the day's articles print as briefs — each
    stating `news.read_demoted` with the parameter that left it out. Each read is cut to the desk's
    `page_cap` by the settle, so a read cannot outgrow the paper.
    """
    # A full feature with no cut (the editor found no legal break) still prints its whole body: the
    # editor priced it at those words, so a cut gate here would leave the page with only its
    # headline and the settlement at zero (ADR-0088 amendment 13 §5).
    pours = [
        feature
        for feature in features
        if feature.mode == "full" and state.facts[feature.item_id].body
    ]
    if not pours:
        return []
    room = _reading_room(state, desk)
    depth = state.plan.inputs.preset.time
    allowance = read_allowance(state.style, desk, depth)
    spends = _ledger_numbers(state)
    taken: list[Feature] = []
    spent = 0.0
    for feature in sorted(pours, key=lambda one: -one.weight):
        minutes = spends.get(f"item.{feature.item_id}.printed")
        if minutes is None:
            # An unpriced cut (a plan without a ledger) prints as a brief: the paper never promises
            # a read it cannot length.
            continue
        if len(taken) >= allowance:
            break
        if taken and spent + minutes > room:
            break
        taken.append(feature)
        spent += minutes
    taken_ids = {feature.item_id for feature in taken}
    for feature in pours:
        if feature.item_id in taken_ids:
            continue
        state.read_demoted.append(
            Reason(
                kind="editor",
                code="news.read_demoted",
                params={
                    "item": feature.item_id,
                    "desk": desk.desk_id,
                    "cause": "read_max",
                    "shape": state.style.pages.shape(depth).name,
                    "page_target": _target(state.style, depth),
                    "reads_max": allowance,
                },
            )
        )
    # The reads print in the reader's order, never in the order they were chosen.
    order = {feature.item_id: index for index, feature in enumerate(features)}
    return sorted(taken, key=lambda one: order[one.item_id])
