"""The cover chooser: one typed rule per family, all of it style data.

The style's `covers.json` states every family: the measured facts that admit it, the
blocks that draw it, the word the folio prints and the rank the editor gives it. This module
measures the day, keeps the families the day admits, ranks them by their stated precedence
and emits one typed reason for each choice. It holds no family table and no per-family branch.
"""

from __future__ import annotations

from collections.abc import Mapping
from dataclasses import dataclass

from app.curated.contracts.common import Reason
from app.curated.contracts.cover_families import CoverFamily
from app.curated.contracts.editorial import EditorialPlan
from app.curated.contracts.facts import ItemFacts, Picture, PictureBand, can_dominate, has_still
from app.curated.contracts.form_route import passes_predicate
from app.curated.contracts.picture_facts import of
from app.curated.contracts.style import Style
from app.curated.flow.picture_width import aspect_of

from ..pieces import pictures_of

#: The folio word for a rundown day comes from words.json, never from this module.
CoverName = str
CoverLayout = CoverFamily


@dataclass(frozen=True)
class CoverChoice:
    """One cover the day can draw, and the typed reason that admits it."""

    layout: CoverLayout
    reason: Reason


def lead_family(style: Style) -> str | None:
    """The chosen Look's cover group, or None when the style names no Looks."""
    look = style.chosen_look()
    return look.lead if look is not None else None


def _measured(plan: EditorialPlan, facts: Mapping[str, ItemFacts]) -> dict[str, str | int | bool]:
    """The typed measures a cover rule may name, each computed once."""
    lead = facts.get(plan.lead) if plan.lead is not None else None
    return {
        "plan.lead_present": lead is not None,
        "plan.printed_count": printed_count(plan),
        "plan.brief_count": brief_count(plan),
        "plan.desk_count": len(plan.desks),
        "plan.lead_kind": lead.kind if lead is not None else "",
        "plan.lead_picture": lead is not None and _can_dominate(lead),
    }


def _admits(family: CoverFamily, measured: Mapping[str, str | int | bool]) -> bool:
    """A family with no predicate is the floor; otherwise any stated rule admits it."""
    return not family.predicates or any(
        passes_predicate(predicate, measured.get(predicate.path)) for predicate in family.predicates
    )


def covers_for(
    plan: EditorialPlan,
    facts: Mapping[str, ItemFacts],
    family: str | None,
    style: Style,
) -> tuple[CoverChoice, ...]:
    """Every cover the day can draw, strongest first, from the one group that answers it.

    A narrow Look tries only its own group; when none of its families can be drawn, the
    whole-paper group is the fallback. Within a group the rows are ranked by the
    `precedence` each family states (higher wins), and a tie falls to the Look's own
    stated order — never to a dict's iteration order and never to the row order of a
    JSON document. A floor family is always admissible. Every choice carries
    `layout.cover_admissible` with the typed code the style stated.
    """
    used = family or "cover"
    families = {one.family_id: one for one in style.cover_families}
    measured = _measured(plan, facts)

    def ranked(group: str) -> list[CoverChoice]:
        """One group's admissible covers, by stated precedence then stated order."""
        out: list[tuple[tuple[int, int], CoverChoice]] = []
        for position, name in enumerate(style.look_families.get(group, ())):
            row = families.get(name)
            if row is None or not (row.floor or _admits(row, measured)):
                continue
            reason = Reason(
                kind="layout",
                code="layout.cover_admissible",
                params={"name": name, "family": group, "match": row.match_code},
            )
            out.append(((-row.precedence, position), CoverChoice(row, reason)))
        out.sort(key=lambda one: one[0])
        return [choice for _rank, choice in out]

    choices = ranked(used)
    if used != "cover" and not choices:
        choices = ranked("cover")
    return tuple(choices)


def _quiet_floor(style: Style) -> int | None:
    """The printed-item floor the style's quiet family states, if it states one."""
    for family in style.cover_families:
        if family.match_code == "quiet":
            for predicate in family.predicates:
                if predicate.path == "plan.printed_count" and predicate.value is not None:
                    return int(predicate.value)
    return None


def is_quiet_day(plan: EditorialPlan, style: Style) -> bool:
    """A lead, and no more printed items than the quiet family allows."""
    floor = _quiet_floor(style)
    return plan.lead is not None and floor is not None and printed_count(plan) <= floor


def has_contents(style: Style, plan: EditorialPlan) -> bool:
    """Whether the day prints a contents page: one author for the front matter's rule.

    A desk paper always prints one, and a day with more features than the style's floor does.
    A quiet day folds it into the cover (owner, capture 3057aeec), and a short day has nothing
    to list. The book decides the page from this answer and the cover reads the same answer for
    its own list, so a feature is never listed twice and never dropped (set 22's census:
    `book.py` and `page.py` each held half the rule).
    """
    return not is_quiet_day(plan, style) and (
        bool(plan.desks) or len(plan.features) > style.pages.contents.min_features
    )


def family_reason(
    style: Style, plan: EditorialPlan, facts: Mapping[str, ItemFacts]
) -> Reason | None:
    """Why the Look's cover group shaped the cover, or None when it did not constrain it."""
    family = lead_family(style)
    if family is None or family == "cover":
        return None
    choices = covers_for(plan, facts, family, style)
    chosen = choices[0].layout if choices else floor_family(style)
    honoured = chosen.family_id in style.look_families.get(family, ())
    return Reason(
        kind="layout",
        code="cover.family" if honoured else "cover.family_fallback",
        params={"family": family, "name": chosen.family_id},
    )


def floor_family(style: Style) -> CoverFamily:
    """The family the style marked as the day's floor."""
    return next(one for one in style.cover_families if one.floor)


def shape_name(layout: CoverLayout, style: Style) -> str:
    """The folio sentence the style states for this family."""
    return style.labels[layout.name_key]


def cover_shape(
    plan: EditorialPlan,
    facts: Mapping[str, ItemFacts],
    family: str | None,
    style: Style,
) -> str:
    """The cover's folio name, from the style and the day's own material."""
    if plan.lead is None:
        return style.labels["cover.name.rundown"]
    choices = covers_for(plan, facts, family, style)
    return shape_name(choices[0].layout if choices else floor_family(style), style)


def printed_count(plan: EditorialPlan) -> int:
    """Every item the day prints: its features and its briefs.

    One author for the day's size. The cover's own measures (`plan.printed_count`,
    `plan.brief_count`), the quiet day's floor and the contents-page rule read these two
    numbers, so no caller counts the plan a second way (set 22's census: `words.py` kept a
    second sum, and the two disagreed by every desk brief the day printed).
    """
    return len(plan.features) + brief_count(plan)


def brief_count(plan: EditorialPlan) -> int:
    """The briefs the day holds: its rundown rows and the rows inside its desks."""
    return sum(len(group.item_ids) for group in plan.rundown) + sum(
        len(desk.briefs) + len(desk.rows) for desk in plan.desks
    )


def _can_dominate(lead: ItemFacts) -> bool:
    """Whether the lead's picture can carry the cover, measured from typed facts."""
    picture = lead.picture
    if picture is None or not has_still(lead):
        return False
    return can_dominate(picture) or of(picture).capacity.shape is None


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
    shape = of(picture).capacity.shape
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


def _opener_picture(
    plan: EditorialPlan, facts: Mapping[str, ItemFacts]
) -> tuple[Picture | None, bool]:
    """The picture the lead's opener prints, and whether that answer is the whole truth.

    The owner's decision of 16 November (plan §8.0): the lead's picture appears once on a
    spread. The cover shows it, so the opener takes the item's *second* picture - a body image -
    and a lead with one picture prints its opener without art rather than the same file twice.
    A lead with no picture states nothing, and the opener is what it always was.
    """
    if plan.lead is None:
        return None, False
    item = facts.get(plan.lead)
    if item is None:
        return None, False
    pictures = pictures_of(item)
    if not pictures:
        return None, False
    # The second picture is asked whether it paints before it is drawn: the picture desk's rule
    # (`desks.has_still`) reads only the item's own still, so the body image is asked as a
    # one-picture view of the item. A body image that is a beacon or one flat tone draws no art
    # and the opener states that plainly (§15 rule 8, DK0402's refusal).
    body = [one for one in pictures[1:] if _paints(item, one)]
    return (body[0] if body else None), True


def _paints(item: ItemFacts, picture: Picture) -> bool:
    """Whether one of the item's pictures is a still a page may draw (`desks.has_still`)."""
    return has_still(item.model_copy(update={"picture": picture}))
