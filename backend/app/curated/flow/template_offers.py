"""The template family's eligibility gate: the names that can change a printed page.

`deskflow._composer` prints the first template in the format's order a desk's material opens
on, unless the walk named one. Naming that first fit, or a template the material cannot open
on (the fit falls back to the first fit), prints the same page as the incumbent. So a template
candidate can change the paper only where a desk opens on a second template, and
`arrange.walked` composes the family only over those names (ADR-0088 amendment 38, reopened by
the corpus template wins on quiet-2026-11-10 phone and watching-2026-11-15 a4).

The probe uses the composer's own filler (`filler_for`) and fit rule (`opens`), so a day whose
desks open on one template each offers nothing and spends no template compose.
"""

from __future__ import annotations

from collections.abc import Mapping

from app.curated.contracts.editorial import EditorialPlan
from app.curated.contracts.facts import ItemFacts
from app.curated.contracts.style import Frame, Style
from app.curated.style_packs import pack_added_formats
from app.curated.typeset import Cut

from . import page_templates as templates
from .compose_page import PageFiller
from .desk_format import DeskPlan, format_spec
from .section_types import Built

# why: a band over nine tenths of the body cannot share its page with its cast · ADR-0088
OPENING_SHARE = 0.9


def filler_for(state: Built, desk: DeskPlan, ids: list[str]) -> PageFiller:
    """One department's page compositor, before its template is chosen."""
    frame = next((one for one in state.style.frames if one.content_px == state.frame_width), None)
    bound = desk.format in pack_added_formats(state.style)
    return PageFiller(
        style=state.style,
        cuts=state.cuts,
        facts=state.facts,
        ids=tuple(ids),
        template=templates.TEMPLATES[0],
        content_px=state.frame_width,
        column_px=state.column_width,
        gutter_px=state.gutter_px,
        desk_id=desk.desk_id,
        line_px=frame.line_px if frame is not None else 24,
        ledger=state.plan.ledger,
        band_gap_px=state.style.tokens.spacing_px[1],
        type_scale=state.type_scale,
        drawn=state.drawn,
        format=format_spec(state.style, desk) if bound else None,
        body_px=(
            frame.height_px - frame.margin_top_px - frame.margin_bottom_px
            if frame is not None
            else None
        ),
    )


def opens(filler: PageFiller, template: templates.Template, body_px: int) -> int:
    """The band's height when this template is a page on this material, else 0."""
    height = filler.opening_px(template)
    return height if 0 < height <= body_px * OPENING_SHARE else 0


def oversized_block(filler: PageFiller, body_px: int) -> tuple[str, str, int] | None:
    """A declared module block with material that cannot fit a fresh page's opening band.

    No material answers zero and is not a refusal: the composer falls back to a text template.
    A block taller than the opening share has material and would be silently dropped, so the
    caller refuses with its field, name and measured height.
    """
    spec = filler.format
    if spec is None or body_px <= 0:
        return None
    for template in templates.TEMPLATES:
        slots = [
            zone.slot
            for band in template.opening
            for zone in band.zones
            if zone.slot in ("module", "module_narrow")
        ]
        if not slots:
            continue
        height = filler.opening_px(template)
        if height > body_px * OPENING_SHARE:
            if slots[0] == "module_narrow":
                return "module_block_narrow", spec.module_block_narrow, height
            return "module_block", spec.module_block, height
    return None


def templates_for(plan: EditorialPlan) -> dict[str, tuple[str, ...]]:
    """The page templates each printed, non-feature department may try."""
    from .deskflow import TEMPLATE_ORDER

    return {
        desk.desk_id: TEMPLATE_ORDER[desk.format]
        for desk in plan.desks
        if desk.item_ids and desk.format in TEMPLATE_ORDER
    }


def template_offers(
    style: Style,
    plan: EditorialPlan,
    facts: Mapping[str, ItemFacts],
    cuts: Mapping[str, Cut],
    frame: Frame,
) -> dict[str, tuple[str, ...]]:
    """The template names that can change a desk's printed page, by desk id.

    The probe is the composer's own material and fit test (`filler_for`, `opens`). The lead
    feature is left out of the probe's ids exactly as `build_desks` leaves it out before
    `_composer`; a paired item the probe still holds can only add offers, never drop a winner.
    """
    from .deskflow import TEMPLATE_ORDER, _body_px, _desk_item_ids, _ordered

    state = Built(
        style=style,
        plan=plan,
        facts=facts,
        cuts=cuts,
        frame_id=frame.frame_id,
        frame_width=frame.content_px,
        column_width=frame.columns_px[0],
        gutter_px=frame.gutter_px,
        scale=1.0,
        type_scale=frame.type_scale,
    )
    body_px = _body_px(state)
    if body_px <= 0:
        return {}
    offers: dict[str, tuple[str, ...]] = {}
    for desk in plan.desks:
        if not desk.item_ids or desk.format not in TEMPLATE_ORDER:
            continue
        state.desk_id = desk.desk_id
        owned = set(desk.item_ids)
        features = [f for f in _ordered(plan) if f.item_id in owned] if plan.features else []
        lead = next((f for f in features if f.item_id == plan.lead), None)
        ids = [one for one in _desk_item_ids(state, desk) if lead is None or one != lead.item_id]
        if not ids:
            continue
        filler = filler_for(state, desk, ids)
        options = [one for name in TEMPLATE_ORDER[desk.format] if (one := templates.by_name(name))]
        fits = [one.name for one in options if opens(filler, one, body_px)]
        if len(fits) > 1:
            offers[desk.desk_id] = tuple(fits[1:])
    return offers
