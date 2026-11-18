"""The page plan around the pages: what drew them, in what colour, in what order.

A page plan carries resolved values, so the reader loads no style (§2.10): the palette
is the colours, the provenance names the engine and every contract's version, and the
reading order is the document order a screen reader follows (§2.9).
"""

from __future__ import annotations

from dataclasses import dataclass

from app.curated.contracts.common import SCHEMA_VERSION
from app.curated.contracts.page_plan import (
    Page,
    PagePlan,
    Palette,
    PrimitiveRef,
    Provenance,
)
from app.curated.contracts.style import Frame, Style

#: Which engine drew the plan, so an edition can be drawn again by the same one (§2.10).
ENGINE = "curated"
ENGINE_VERSION = "1"


@dataclass(frozen=True)
class Edition:
    """What the plan needs to name itself: the edition, its section and its item."""

    edition_id: str
    section: str
    item_id: str


def page_plan(style: Style, frame: Frame, pages: list[Page], edition: Edition) -> PagePlan:
    """The plan around the pages: its provenance, its palette and its reading order."""
    return PagePlan(
        schema_version=SCHEMA_VERSION,
        edition_id=edition.edition_id,
        frame_id=frame.frame_id,
        provenance=Provenance(
            engine=ENGINE,
            engine_version=ENGINE_VERSION,
            style_name=style.name,
            style_version=style.version,
            contract_versions={
                "facts": SCHEMA_VERSION,
                "editorial": SCHEMA_VERSION,
                "style": SCHEMA_VERSION,
                "page_plan": SCHEMA_VERSION,
            },
        ),
        palette=palette(style),
        pages=pages,
        reading_order=[
            PrimitiveRef(page_n=page.n, index=index)
            for page in pages
            for index in range(len(page.primitives))
        ],
    )


def palette(style: Style) -> Palette:
    """The colours the edition prints in, resolved ONCE from the reader's Look (§2.10).

    The Look is data: its ground, its type, its accent and its second picture colour fill
    the stock, chalk, accent and soft slots. The paper and its ink stay the style's tokens,
    because both the dark House Look and the light Daylight Look print their body pages on
    the same paper. A style that names no Looks keeps the old colour-option resolution, so
    the field is additive and no stored plan changes shape.
    """
    tokens = style.tokens.colours
    look = style.chosen_look()
    if look is not None:
        return Palette(
            stock=look.stock,
            accent=look.accent,
            paper=tokens.get("paper", "#ffffff"),
            ink=tokens.get("ink", "#000000"),
            chalk=look.ink,
            soft=look.second,
        )
    option = next((o for o in style.options if o.option_id == "colour"), None)
    chosen = str(option.default).lower() if option else "none"
    return Palette(
        stock=tokens.get(f"{chosen}-stock", tokens.get("paper", "#ffffff")),
        accent=tokens.get(f"{chosen}-accent", tokens.get("ink", "#000000")),
        paper=tokens.get("paper", "#ffffff"),
        ink=tokens.get("ink", "#000000"),
        chalk=tokens.get("chalk", "#ffffff"),
        soft=tokens.get("soft", tokens.get("ink", "#000000")),
    )
