"""The vocabulary a rule is written in: what a finding is, and what it may read.

A rule is one function from a `Context` to the findings that page plan earns. The
`Context` holds the four documents the critic is allowed to see — the plan, the edition it
realises and the style it was composed with — plus the frame. `RuleRow` is a finding: a
structured reason and the page it is about, with the rule's own name in the code.

Nothing here decides anything. The families that use it are `space.py` (where the page's
boxes are), `text.py` (what the words say) and `membership.py` (whether the edition's
items are all printed once).
"""

from __future__ import annotations

from collections.abc import Mapping
from dataclasses import dataclass
from typing import Any

from app.curated.contracts.art import ArtRules
from app.curated.contracts.common import Reason
from app.curated.contracts.editorial import EditorialPlan
from app.curated.contracts.facts import ItemFacts
from app.curated.contracts.page_plan import Page, PagePlan
from app.curated.contracts.style import Frame, Style

from ..geometry import Box, boxes_of, content_area


@dataclass(frozen=True)
class RuleRow:
    """One finding: which rule, which page, and why — as a structured reason.

    `page` is `None` for a finding about the edition rather than one page. The rule's
    name is the code's first segment, so a row can never say it came from one rule and
    carry another's code.
    """

    finding: Reason
    page: int | None = None

    @property
    def code(self) -> str:
        """The finding's code, e.g. `hole.too_large`."""
        return self.finding.code

    @property
    def rule(self) -> str:
        """The `check.mjs` row this finding ports, e.g. `hole`."""
        return self.finding.code.split(".", 1)[0]

    @property
    def params(self) -> dict[str, Any]:
        """The values the report prints: counts and names, never a page's prose."""
        return dict(self.finding.params)


def _row(code: str, page: int | None = None, **params: Any) -> RuleRow:
    """One finding, with the reason the contract wants (`kind` = a recorded limit)."""
    return RuleRow(Reason(kind="limit", code=code, params=params), page)


@dataclass(frozen=True)
class Context:
    """The four documents one rule reads, and the frame they were composed for."""

    plan: PagePlan
    editorial: EditorialPlan
    facts: Mapping[str, ItemFacts]
    style: Style
    frame: Frame

    @classmethod
    def of(
        cls,
        plan: PagePlan,
        editorial: EditorialPlan,
        facts: Mapping[str, ItemFacts],
        style: Style,
    ) -> Context:
        """The context for a plan, with the frame the style composed it for."""
        frame = next((f for f in style.frames if f.frame_id == plan.frame_id), None)
        if frame is None:
            raise KeyError(f"the style `{style.name}` has no frame `{plan.frame_id}`")
        return cls(plan, editorial, facts, style, frame)

    @property
    def art(self) -> ArtRules:
        """The art judge's limits, as the style states them (`contracts/art.py`)."""
        return self.style.art

    @property
    def content(self) -> Box:
        """The content area: the frame less its margins (page kit §2)."""
        return content_area(self.frame)

    @property
    def last_page(self) -> int:
        """The edition's last page number."""
        return self.plan.pages[-1].n

    def boxes(self, page: Page) -> list[Box]:
        """One page's primitives, as rectangles."""
        return boxes_of(page)

    def texts(self, page: Page) -> list[Box]:
        """The boxes that print text, which is what overlaps, touches and sits on rules."""
        return [
            box
            for box in boxes_of(page)
            if box.primitive is not None and box.primitive.type in ("text", "rows")
        ]
