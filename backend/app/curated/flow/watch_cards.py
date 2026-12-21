"""Whether a watch_grid desk's material prints as picture cards instead of the programme slate.

A watch_grid format whose `card_when` facts match usable portrait cover art prints the style's
`watch-grid-cell` cards, not the Screening Room's type marquee and pictureless slate rows. The
question is the material's own: the format row's predicates and the night's facts, never a desk
name. A pictureless or refused day keeps the Screening Room the programme tests pin.
"""

from __future__ import annotations

from app.curated.contracts.form_route import passes_predicate, resolve_fact

from . import screening_room
from .desk_format import DeskPlan, format_spec
from .section_types import Built


def prints_program(state: Built, desk: DeskPlan, ids: list[str]) -> bool:
    """Whether this programme desk prints the Screening Room slate, not grid cards."""
    spec = format_spec(state.style, desk)
    if spec.body_shape != "program":
        return False
    if not spec.card_when:
        return True
    for item_id in ids:
        item = state.facts.get(item_id)
        if item is None or not screening_room.card_still(item):
            continue
        if all(
            passes_predicate(one, resolve_fact(one.path, [item], tuple(item.entries)))
            for one in spec.card_when
        ):
            return False
    return True
