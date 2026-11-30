"""The cover chooser: one typed rule per family, all of it style data.

The style's `covers.json` states every family: the measured facts that admit it, the
blocks that draw it and the word the folio prints. This module measures the day, tries
the families in the Look's stated order and emits one typed reason for each choice.
It holds no family table and no per-family branch.
"""

from __future__ import annotations

from collections.abc import Mapping
from dataclasses import dataclass

from app.curated.contracts.common import Reason
from app.curated.contracts.cover_families import CoverFamily
from app.curated.contracts.editorial import EditorialPlan
from app.curated.contracts.facts import ItemFacts, PictureBand, can_dominate
from app.curated.contracts.form_route import passes_predicate
from app.curated.contracts.picture_facts import of
from app.curated.contracts.style import Style
from app.curated.flow.blocks import aspect_of
from app.curated.flow.desks import has_still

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
        "plan.printed_count": _printed(plan),
        "plan.brief_count": _briefs(plan),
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
    """Every cover the day can draw, in the Look's stated order.

    A narrow Look tries only its group; when none of its families can be drawn, the
    whole-paper group is the fallback. A floor family is always admissible. Every
    choice carries `layout.cover_admissible` with the typed code the style stated.
    """
    used = family or "cover"
    families = {one.family_id: one for one in style.cover_families}
    order = style.look_families.get(used, style.look_families["cover"])
    measured = _measured(plan, facts)
    found: dict[str, CoverChoice] = {}

    def admit(name: str, from_group: str) -> None:
        if name not in found and name in families:
            row = families[name]
            found[name] = CoverChoice(
                row,
                Reason(
                    kind="layout",
                    code="layout.cover_admissible",
                    params={"name": name, "family": from_group, "match": row.match_code},
                ),
            )

    for name in order:
        if families[name].floor or _admits(families[name], measured):
            admit(name, used)
    if used != "cover" and not found:
        for name in style.look_families["cover"]:
            if families[name].floor or _admits(families[name], measured):
                admit(name, "cover")
    return tuple(found.values())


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
    return plan.lead is not None and floor is not None and _printed(plan) <= floor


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


def _printed(plan: EditorialPlan) -> int:
    """Every item the cover promises: its features and the day's briefs."""
    return len(plan.features) + _briefs(plan)


def _briefs(plan: EditorialPlan) -> int:
    """How many briefs the day holds: its rundown rows and the rows inside its desks."""
    return sum(len(group.item_ids) for group in plan.rundown) + sum(
        len(desk.briefs) + len(desk.rows) for desk in plan.desks
    )


def _can_dominate(lead: ItemFacts) -> bool:
    """Whether the lead's picture can carry the cover, measured from typed facts."""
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
