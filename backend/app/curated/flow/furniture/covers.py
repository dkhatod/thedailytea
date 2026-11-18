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
matches wins, which is why a thin day never prints a briefing grid and a watching paper
keeps its still.
"""

from __future__ import annotations

from collections.abc import Mapping
from dataclasses import dataclass
from typing import Literal

from app.curated.contracts.common import Reason
from app.curated.contracts.editorial import EditorialPlan
from app.curated.contracts.facts import ItemFacts, can_dominate
from app.curated.flow.desks import has_still

#: A day that prints this many items or fewer is a quiet day: there is little to promise,
#: so the cover prints its first rows and stops (the owner's quiet cover, plan §8.0). The
#: count is every item the cover promises — the features and the briefs — because a day of
#: two features and fifteen briefs is not a quiet day.
QUIET_AT_MOST = 2

#: A day with this many briefs is a briefing day: the cover prints the briefs themselves. A
#: desk paper's briefs live in its desks, so both counts together are the day's news.
NEWS_HEAVY = 8

#: How many "also today" rows each layout lists; `None` lists every other feature.
CoverName = Literal["quiet", "briefing", "sections", "video-lead", "picture-lead", "type-only"]

#: The name each layout prints in the folio, in the paper's own words (`covers.html`).
#: The whole line, because the folio's block states the slot alone: `Cover · picture lead`.
SHAPE_NAMES: dict[CoverName, str] = {
    "quiet": "Cover · quiet",
    "briefing": "Cover · briefing",
    "sections": "Cover · sections",
    "video-lead": "Cover · video lead",
    "picture-lead": "Cover · picture lead",
    "type-only": "Cover · type only",
}

#: The name a rundown edition prints in its folio: no feature leads, so the paper says so.
RUNDOWN_SHAPE = "Cover · rundown"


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
        rule=f"no lead, or {QUIET_AT_MOST} printed items or fewer",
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
        rule="a paper of desks leads with its contents",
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
        lead_block="cover-lead-type",
        picture=False,
        list_rows=None,
    ),
}

#: The kinds whose lead is a video: the cover prints its still and a play mark.
_VIDEO = ("video", "episode")


def choose_cover(plan: EditorialPlan, facts: Mapping[str, ItemFacts]) -> CoverLayout:
    """The day's cover: the first of the six rules that the day's material matches.

    The order is the shape of the day, widest first: a thin paper is quiet whatever leads
    it; a video is the day's own shape, so a watching paper keeps its still even when it
    prints desks; a paper of desks leads with its contents (the cover cannot list five
    departments' briefs); a day of briefs is a briefing; then the lead's picture decides.
    """
    if plan.lead is None or _printed(plan) <= QUIET_AT_MOST:
        return LAYOUTS["quiet"]
    lead = facts.get(plan.lead)
    if lead is not None and lead.kind in _VIDEO:
        return LAYOUTS["video-lead"]
    if len(plan.desks) > 1:
        return LAYOUTS["sections"]
    if _briefs(plan) >= NEWS_HEAVY:
        return LAYOUTS["briefing"]
    if lead is not None and _can_dominate(lead):
        return LAYOUTS["picture-lead"]
    return LAYOUTS["type-only"]


def shape_name(layout: CoverLayout) -> str:
    """The layout's name for the folio: `Cover · picture lead`."""
    return SHAPE_NAMES[layout.name]


def cover_shape(plan: EditorialPlan, facts: Mapping[str, ItemFacts]) -> str:
    """The cover's name for the folio, from the day's own material.

    A folio is drawn by the page's furniture, which knows the plan and the facts and not
    the page: so this reads the same rule the cover draws by, and a rundown edition — which
    has no feature to lead with — says so instead of naming a layout it did not use.
    """
    if plan.lead is None:
        return RUNDOWN_SHAPE
    return shape_name(choose_cover(plan, facts))


def cover_reason(layout: CoverLayout) -> Reason:
    """The choice as the structured reason the plan carries (`layout`, `cover.chosen`)."""
    return Reason(
        kind="layout", code="cover.chosen", params={"name": layout.name, "rule": layout.rule}
    )


def _printed(plan: EditorialPlan) -> int:
    """Every item the cover promises: its features and the day's briefs."""
    return len(plan.features) + _briefs(plan)


def _briefs(plan: EditorialPlan) -> int:
    """How many briefs the day holds: its rundown rows and the rows inside its desks."""
    return sum(len(group.item_ids) for group in plan.rundown) + sum(
        len(desk.briefs) + len(desk.rows) for desk in plan.desks
    )


def _can_dominate(lead: ItemFacts) -> bool:
    """Whether the lead's picture can carry the cover: it paints, and it is large enough.

    Two questions, both from facts: `has_still` (a picture that will paint nothing never earns
    a frame, whatever its size) and the contract's own `can_dominate` (a shape and a
    measurement that hold half a page). A cover whose plate is a void or a spacer gets the
    type cover instead (the owner's rule, 17 November).
    """
    return lead.picture is not None and has_still(lead) and can_dominate(lead.picture)
