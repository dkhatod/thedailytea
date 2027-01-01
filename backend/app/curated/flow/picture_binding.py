"""The composer's source-picture check: every source picture proves its owner and binding."""

from __future__ import annotations

from collections.abc import Mapping

from app.curated.contracts.common import Reason
from app.curated.contracts.facts import ItemFacts
from app.curated.contracts.page_plan import PagePlan
from app.curated.contracts.picture_provenance import PictureProvenance, source_picture_problem
from app.curated.runtime import memo as memo_mod

from .placement_errors import FlowError


class PictureBindingRefused(FlowError):
    """A plan picture cannot prove its owner, address, credit or frozen digest."""

    code = "picture_source_refused"

    def __init__(self, reason: Reason) -> None:
        self.reason = reason
        super().__init__(f"picture binding refused: {reason.code}")


def require_proven_pictures(paper: PagePlan, facts: Mapping[str, ItemFacts]) -> None:
    """Refuse a plan whose source picture cannot prove its owner facts."""
    memo = memo_mod.active()
    cache = (
        memo.reuse("provenance", facts, lambda: PictureProvenance(facts))
        if memo is not None
        else PictureProvenance(facts)
    )
    for page in paper.pages:
        for primitive in page.primitives:
            problem = source_picture_problem(primitive, facts, cache=cache)
            if problem is not None:
                raise PictureBindingRefused(problem)


__all__ = ["PictureBindingRefused", "require_proven_pictures"]
