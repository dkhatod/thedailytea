"""Whether a desk's marquee page carries the edition's one interior stage."""

from __future__ import annotations

from app.curated.contracts.editorial import DeskPlan

from .section_types import Built


def stages_desk(state: Built, desk: DeskPlan) -> bool:
    """Whether this desk's marquee page carries the edition's one interior stage.

    A stage is a page drawn on the Look's ground, so it is never the paper's last page: beside
    the back cover it reads as a second cover. A desk that closes the paper therefore stages
    nothing — the paper's last desk is the one answered here, and every other desk has a section
    of its own after it. The cover is never at risk: the contents page stands between it and
    the body (the cover is page 1, the contents page 2).
    """
    printed = [one.desk_id for one in state.plan.desks if one.item_ids]
    return bool(printed) and printed[-1] != desk.desk_id
