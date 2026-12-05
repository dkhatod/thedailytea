"""Where a chosen form lands in the stream: one registry, one function per form.

The negotiation chooses a form and a still; this module is the one place that says how the choice
changes the stream before the pour. A form with no entry lands as a leaf (`stream.apply_leaf`,
the slot kinds `dedicated` and `inline`). A new in-flow form adds one entry here, one geometry in
`forms.py` and one row in `beat.json`; `offer.py` does not change.
"""

from __future__ import annotations

from collections.abc import Callable, Mapping, Sequence

from app.curated.contracts.facts import ItemFacts
from app.curated.contracts.style import Style, TypeScale
from app.curated.typeset import Cut

from ..section_types import Section
from .jut import apply_jut
from .negotiate import BeatDecision
from .stream import apply_leaf

Landing = Callable[..., "tuple[Section, ...] | None"]


def _leaf(
    decision: BeatDecision,
    sections: Sequence[Section],
    facts: Mapping[str, ItemFacts],
    style: Style,
    cuts: Mapping[str, Cut],
    width_px: int,
    type_scale: TypeScale | None,
) -> tuple[Section, ...] | None:
    kind = decision.geometry.params["slot_kind"]
    return apply_leaf(
        sections,
        facts,
        style,
        cuts,
        decision.item_id,
        decision.still.block_index,
        width_px,
        slot_kind=kind,
        type_scale=type_scale,
        stock_ground=decision.geometry.params.get("room") if kind == "dedicated" else None,
    )


def _jut(
    decision: BeatDecision,
    sections: Sequence[Section],
    facts: Mapping[str, ItemFacts],
    style: Style,
    cuts: Mapping[str, Cut],
    width_px: int,
    type_scale: TypeScale | None,
) -> tuple[Section, ...] | None:
    return apply_jut(sections, decision.item_id, decision.still.block_index)


#: How each form lands. A form outside the map lands as a leaf.
LANDINGS: dict[str, Landing] = {"jut": _jut}


def land(
    decision: BeatDecision,
    sections: Sequence[Section],
    facts: Mapping[str, ItemFacts],
    style: Style,
    cuts: Mapping[str, Cut],
    width_px: int,
    type_scale: TypeScale | None = None,
) -> tuple[Section, ...] | None:
    """The stream as the decision lands it; `None` leaves the stream as authored."""
    return LANDINGS.get(decision.form_id, _leaf)(
        decision, sections, facts, style, cuts, width_px, type_scale
    )
