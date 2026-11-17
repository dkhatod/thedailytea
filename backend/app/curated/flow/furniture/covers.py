"""The six approved covers, and the one line that picks one from the day's shape.

The owner approved six covers (`docs/mockups/curated-edition/covers.html`, plan §8.0): a
picture lead, a video lead, a type-only cover, a briefing for a news-heavy day, a quiet day,
and a contents-led cover for a paper with sections. The masthead is the same every day; the
cover changes because the day changes, so a reader knows the shape of the day before reading
a word.

This module only *chooses*. What each cover draws is the style's blocks
(`cover-lead`, `cover-lead-video`, `cover-line`, ...), so a designer changes a cover without
touching the rule, and the rule is one sentence per layout that a test can read.

Each choice is a structured reason (`{kind: "layout", code: "cover.chosen", params: {name,
rule}}`, ADR-0088 amendment 01): the page carries it, so the station can say why today's
cover looks like this. The order below is the order the rules are tried; the first that
matches wins, which is why a quiet day never prints a briefing grid.
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import Literal

from app.curated.contracts.common import Reason
from app.curated.contracts.editorial import EditorialPlan
from app.curated.contracts.facts import ItemFacts, can_dominate

#: A day with this many features or fewer is a quiet day: the cover prints its first rows and
#: stops, because there is nothing more to promise (the owner's quiet cover, plan §8.0).
QUIET_AT_MOST = 2

#: A day with this many briefs is a briefing day: the cover prints the briefs themselves.
NEWS_HEAVY = 8

#: How many "also today" rows each layout lists; `None` lists every other feature.
CoverName = Literal["quiet", "briefing", "sections", "video-lead", "picture-lead", "type-only"]


@dataclass(frozen=True)
class CoverLayout:
    """One of the six approved covers, as the rule and the blocks that draw it."""

    name: CoverName
    rule: str
    lead_block: str
    picture: bool
    list_rows: int | None
    contents: bool = False


#: The six approved covers, the rule that picks each, and how it draws (plan §8.0).
LAYOUTS: dict[CoverName, CoverLayout] = {
    "quiet": CoverLayout(
        name="quiet",
        rule="no feature to lead with",
        lead_block="cover:quiet",
        picture=False,
        list_rows=None,
    ),
    "briefing": CoverLayout(
        name="briefing",
        rule=f"{NEWS_HEAVY} or more briefs, so the day is a briefing",
        lead_block="cover:briefing",
        picture=False,
        list_rows=None,
        contents=True,
    ),
    "sections": CoverLayout(
        name="sections",
        rule="a paper with sections leads with its contents",
        lead_block="cover:contents",
        picture=False,
        list_rows=None,
        contents=True,
    ),
    "video-lead": CoverLayout(
        name="video-lead",
        rule="the lead is a video",
        lead_block="cover-lead-video",
        picture=True,
        list_rows=None,
    ),
    "picture-lead": CoverLayout(
        name="picture-lead",
        rule="the lead has a picture that can carry the cover",
        lead_block="cover-lead",
        picture=True,
        list_rows=None,
    ),
    "type-only": CoverLayout(
        name="type-only",
        rule="the lead has no picture that can carry the cover",
        lead_block="cover-lead",
        picture=False,
        list_rows=None,
    ),
}

#: The kinds whose lead is a video: the cover prints its still and a play mark.
_VIDEO = ("video", "episode")


def choose_cover(plan: EditorialPlan, facts: dict[str, ItemFacts]) -> CoverLayout:
    """The day's cover: the first of the six rules that the day's material matches."""
    if plan.lead is None or len(plan.features) <= QUIET_AT_MOST:
        return LAYOUTS["quiet"]
    lead = facts.get(plan.lead)
    if _briefs(plan) >= NEWS_HEAVY:
        return LAYOUTS["briefing"]
    if len(plan.desks) > 1:
        return LAYOUTS["sections"]
    if lead is not None and lead.kind in _VIDEO:
        return LAYOUTS["video-lead"]
    if lead is not None and _can_dominate(lead):
        return LAYOUTS["picture-lead"]
    return LAYOUTS["type-only"]


def cover_reason(layout: CoverLayout) -> Reason:
    """The choice as the structured reason the plan carries (`layout`, `cover.chosen`)."""
    return Reason(
        kind="layout", code="cover.chosen", params={"name": layout.name, "rule": layout.rule}
    )


def _briefs(plan: EditorialPlan) -> int:
    """How many briefs the day holds: every rundown row, the count the briefing rule reads."""
    return sum(len(group.item_ids) for group in plan.rundown)


def _can_dominate(lead: ItemFacts) -> bool:
    """Whether the lead's picture can carry the cover, measured or not (contracts' answer)."""
    return lead.picture is not None and can_dominate(lead.picture)
