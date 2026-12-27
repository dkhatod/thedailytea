"""The section colophon: a short printable account of the choices the page made."""

from __future__ import annotations

from collections.abc import Mapping, Sequence

from app.curated.contracts.common import Reason
from app.curated.contracts.page_plan import Primitive
from app.curated.contracts.procedural_section import (
    SectionContract,
    SectionInput,
    SectionOffer,
)
from app.curated.contracts.style import Frame, Style
from app.curated.typeset import Cut

from .section_text import Box, text_primitive, word


def build_colophon(
    style: Style,
    frame: Frame,
    contract: SectionContract,
    input_: SectionInput,
    offers: Sequence[SectionOffer],
    *,
    form: str,
    featured: str,
    palette_source: str,
    palette_digest: str,
    palette_adjustments: int,
    palette_fallback: str | None,
    x: int,
    y: int,
    width: int,
    cuts: Mapping[str, Cut],
    findings: list[Reason],
) -> tuple[list[Primitive], Box | None, int]:
    roles = contract.type_roles
    layout = contract.layout
    lines: list[str] = []
    heading = word(style, "section.colophon")
    if heading:
        lines.append(heading)
    decisions = word(
        style,
        "section.colophon.decisions",
        mode=input_.mode,
        form=form,
        featured=featured,
        seed=input_.seed,
        section=input_.name,
    )
    if decisions:
        lines.append(decisions)
    palette_line = word(
        style,
        "section.colophon.palette",
        source=palette_source,
        digest=palette_digest,
        adjustments=palette_adjustments,
        fallback=palette_fallback or "none",
    )
    if palette_line:
        lines.append(palette_line)
    credits: list[str] = []
    for offer in offers:
        if offer.credit:
            credits.append(offer.credit)
        if offer.picture and offer.picture.credit:
            credits.append(offer.picture.credit)
        credits.extend(offer.facts.credits)
    credit_line = word(
        style,
        "section.colophon.credits",
        credits=style.labels.get("section.credit_sep", " · ").join(dict.fromkeys(credits)),
    )
    if credit_line:
        lines.append(credit_line)
    if not lines:
        return [], None, 0
    primitives: list[Primitive] = []
    boxes: dict[str, Box] = {}
    start = y
    cursor = y
    for index, text in enumerate(lines):
        if index:
            cursor += layout.credit_gap_px
        placed = text_primitive(
            style,
            frame,
            roles.colophon,
            text,
            x=x,
            y=cursor,
            width=width,
            cuts=cuts,
            item_id=None,
            group_id=f"section:{input_.id}:colophon",
            findings=findings,
        )
        if placed is None:
            continue
        primitive, box = placed
        primitives.append(primitive)
        boxes["colophon"] = box
        cursor = box[1] + box[3]
    if not primitives:
        return [], None, 0
    box = (x, start, width, max(0, cursor - start))
    boxes["colophon"] = box
    return primitives, box, max(0, cursor - start)


__all__ = ["build_colophon"]
