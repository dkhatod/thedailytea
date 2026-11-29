"""The six approved covers, and the one line that picks one from the day's shape.

The owner approved six covers (`docs/mockups/curated-edition/covers.html`, plan §8.0): a
picture lead, a video lead, a type-only cover, a briefing for a news-heavy day, a quiet day,
and a contents-led cover for a paper with sections. The masthead is the same every day; the
cover changes because the day changes, so a reader knows the shape of the day before reading
a word.

This module only *chooses*. What each cover draws is the style's blocks
(`cover-lead`, `cover-lead-video`, `cover-line`, ...), so a designer changes a cover without
touching the rule, and the rule is one sentence per layout that a test can read.

Each choice is a rule the day's material matches; the folio states the chosen shape, so the
paper names it without a second finding. The order below is the order the rules are tried;
the first that matches wins, which is why a thin day never prints a briefing grid and a
watching paper keeps its still.
"""

from __future__ import annotations

from collections.abc import Mapping
from dataclasses import dataclass
from typing import Literal

from app.curated.contracts.common import Reason
from app.curated.contracts.editorial import EditorialPlan
from app.curated.contracts.facts import ItemFacts, PictureBand, can_dominate
from app.curated.contracts.style import Style
from app.curated.flow.blocks import aspect_of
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

#: The typed code behind each layout's rule, for `layout.cover_admissible`. The
#: style's sentence reads these codes, never the layout's prose rule.
MATCH_CODES: dict[CoverName, str] = {
    "quiet": "quiet",
    "briefing": "briefing",
    "sections": "sections",
    "video-lead": "video_lead",
    "picture-lead": "picture_lead",
    "type-only": "type_only",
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


@dataclass(frozen=True)
class CoverChoice:
    """One cover the day can draw, and the typed reason that admits it."""

    layout: CoverLayout
    reason: Reason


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
        rule="a paper of desks leads with its ranked picks",
        lead_block="cover-sections",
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

#: The covers a Look's lead family lets the day choose within, in the order the rules try.
#: `cover` is the whole paper (today's House choice): every shape is possible, so the day's
#: own material decides. `type` keeps the type-led covers, `full` the picture leads and
#: `split` the contents cover. The lists are data a designer can read, not new code per Look.
LEAD_FAMILIES: dict[str, tuple[CoverName, ...]] = {
    "cover": ("quiet", "video-lead", "sections", "briefing", "picture-lead", "type-only"),
    "type": ("quiet", "briefing", "type-only"),
    "full": ("video-lead", "picture-lead"),
    "split": ("sections",),
}


def lead_family(style: Style) -> str | None:
    """The chosen Look's cover family, or None when the style names no Looks."""
    look = style.chosen_look()
    return look.lead if look is not None else None


def covers_for(
    plan: EditorialPlan,
    facts: Mapping[str, ItemFacts],
    family: str | None = None,
) -> tuple[CoverChoice, ...]:
    """Every cover the day can draw, in the order the rules are tried.

    A narrow Look tries only its family; when none of those layouts can be drawn,
    the day's own family is the fallback, as it is in `choose_cover`. The
    `type-only` floor is always a choice in the families that include it. Every
    choice carries `layout.cover_admissible` with the code of the rule that matched,
    so the judge can rank whole papers and print which cover rule won.
    """
    used = family or "cover"
    order = LEAD_FAMILIES.get(used, LEAD_FAMILIES["cover"])
    found: dict[CoverName, CoverChoice] = {}

    def admit(name: CoverName, from_family: str) -> None:
        if name not in found:
            found[name] = CoverChoice(
                LAYOUTS[name],
                Reason(
                    kind="layout",
                    code="layout.cover_admissible",
                    params={
                        "name": name,
                        "family": from_family,
                        "match": MATCH_CODES[name],
                    },
                ),
            )

    for name in order:
        if name == "type-only" or _matches(name, plan, facts):
            admit(name, used)
    if used != "cover" and not found:
        for name in LEAD_FAMILIES["cover"]:
            if name == "type-only" or _matches(name, plan, facts):
                admit(name, "cover")
    return tuple(found.values())


def choose_cover(
    plan: EditorialPlan,
    facts: Mapping[str, ItemFacts],
    family: str | None = None,
) -> CoverLayout:
    """The day's cover: the first admissible choice of `covers_for`.

    The single-answer callers (the book's cover claim and the drawn cover) still
    need one layout. They get the same first match as before: a thin paper is quiet,
    a watching paper keeps its video still, a paper of desks leads with its contents,
    and a narrow Look whose family cannot draw falls back to the day's own cover.
    """
    choices = covers_for(plan, facts, family)
    return choices[0].layout if choices else LAYOUTS["type-only"]


def is_quiet_day(plan: EditorialPlan) -> bool:
    """A quiet day: a lead, and at most two printed items (the cover's own rule).

    A day with no lead is a rundown edition, not a quiet one: its cover is the rundown's own
    street of rows. The quiet fold applies only to the quiet cover, on both frames.
    """
    return plan.lead is not None and _printed(plan) <= QUIET_AT_MOST


def _matches(name: CoverName, plan: EditorialPlan, facts: Mapping[str, ItemFacts]) -> bool:
    """Whether the day's material can draw this cover."""
    if name == "quiet":
        return plan.lead is None or is_quiet_day(plan)
    lead = facts.get(plan.lead) if plan.lead is not None else None
    if name == "video-lead":
        return lead is not None and lead.kind in _VIDEO
    if name == "sections":
        return len(plan.desks) > 1
    if name == "briefing":
        return _briefs(plan) >= NEWS_HEAVY
    if name == "picture-lead":
        return lead is not None and _can_dominate(lead)
    return True


def family_reason(
    style: Style, plan: EditorialPlan, facts: Mapping[str, ItemFacts]
) -> Reason | None:
    """Why the Look's lead family shaped the cover, or None when it did not constrain it.

    The `cover` family is the whole paper, so it states nothing. A narrower family that the
    day can honour states the family and the shape it chose (`cover.family`); one the day
    cannot draw states the fallback and the family it missed (`cover.family_fallback`).
    """
    family = lead_family(style)
    if family is None or family == "cover":
        return None
    chosen = choose_cover(plan, facts, family)
    honoured = chosen.name in LEAD_FAMILIES.get(family, ())
    return Reason(
        kind="layout",
        code="cover.family" if honoured else "cover.family_fallback",
        params={"family": family, "name": chosen.name},
    )


def shape_name(layout: CoverLayout) -> str:
    """The layout's name for the folio: `Cover · picture lead`."""
    return SHAPE_NAMES[layout.name]


def cover_shape(
    plan: EditorialPlan,
    facts: Mapping[str, ItemFacts],
    family: str | None = None,
) -> str:
    """The cover's name for the folio, from the day's own material.

    A folio is drawn by the page's furniture, which knows the plan and the facts and not
    the page: so this reads the same rule the cover draws by, and a rundown edition — which
    has no feature to lead with — says so instead of naming a layout it did not use.
    """
    if plan.lead is None:
        return RUNDOWN_SHAPE
    return shape_name(choose_cover(plan, facts, family))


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


def picture_block(style: Style, lead: ItemFacts) -> tuple[str, Reason]:
    """The cover's picture block and the reason for choosing it.

    magazine.html's `coverPage`: `cw = ratio > 1 ? 240 : 646`, and `.cover-art .art` fills
    85 % of that. The choice is the shape fact (DK0471): a portrait takes the narrow slot,
    and a `whole` picture whose band is square or landscape takes it too, so lettering and
    cover art print at their own shape rather than as a 646 px band. The reason travels to
    the book, which records it once on the edition's findings (OakNova, 23 November).
    """
    picture = lead.picture
    if picture is None:
        return "cover-picture", Reason(
            kind="layout",
            code="cover.picture_choice",
            params={"block": "cover-picture", "band": "none"},
        )
    shape = picture.shape
    band = shape.band if shape is not None else None
    aspect = shape.aspect if shape is not None else None
    if band is None:
        across, down = (int(side) for side in aspect_of(style, picture).split(":"))
        aspect = aspect or across / down
        band = PictureBand.PORTRAIT if down > across else None
    whole = bool(shape and shape.whole)
    if band is PictureBand.PORTRAIT or (
        whole and band in (PictureBand.SQUARE, PictureBand.LANDSCAPE)
    ):
        block = "cover-picture-portrait"
    else:
        block = "cover-picture"
    params: dict[str, str | float | bool] = {
        "block": block,
        "band": band.value if band is not None else "none",
        "whole": whole,
    }
    if aspect is not None:
        params["aspect"] = round(aspect, 3)
    if shape is not None and shape.unmeasured:
        params["unmeasured"] = True
    return block, Reason(kind="layout", code="cover.picture_choice", params=params)
