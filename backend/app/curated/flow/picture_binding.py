"""The composer's source-picture check: every source picture proves its owner and binding."""

from __future__ import annotations

from collections.abc import Mapping

from app.curated.contracts.common import Reason
from app.curated.contracts.facts import ItemFacts
from app.curated.contracts.page_plan import PagePlan
from app.curated.contracts.picture_provenance import source_picture_problem

from .placement_errors import FlowError


class PictureBindingRefused(FlowError):
    """A plan picture cannot prove its owner, address, credit or frozen digest."""

    code = "picture_source_refused"

    def __init__(self, reason: Reason) -> None:
        self.reason = reason
        super().__init__(f"picture binding refused: {reason.code}")


def require_proven_pictures(paper: PagePlan, facts: Mapping[str, ItemFacts]) -> None:
    """Refuse a plan whose source picture cannot prove its owner facts."""
    for page in paper.pages:
        for primitive in page.primitives:
            problem = source_picture_problem(primitive, facts)
            if problem is not None:
                raise PictureBindingRefused(problem)


__all__ = ["PictureBindingRefused", "require_proven_pictures"]
