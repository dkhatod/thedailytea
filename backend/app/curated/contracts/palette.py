"""The colours an edition prints in: the house palette, and each Look's own.

A page plan carries resolved colours, so the reader loads no style (§2.10). This module is
the one resolution, and it lives with the contracts because two readers need the same
answer: the flow that writes a page's palette, and the judge that proves every colour a page
prints came from the house hand, a Look, or one of the page's own pictures
(`critic/art/lineage.py`). The critic may not import the flow, so the resolution it re-reads
cannot live there.

The recipes are the plan's own, never a second copy: `contracts.common.mix` steps one colour
toward another, and `contracts.common.mount_tint` states the pale mount.
"""

from __future__ import annotations

from app.curated.contracts.common import contrast_ratio, mix, mount_tint

from .page_plan import Palette
from .style import Look, Style

#: The strength the muted ink keeps of the page's own ink (ADR-0088 §6c): 0.62 composited
#: to 4.34:1 on the cream sheet, under the 4.5 floor; 0.68 composites to 5.26:1.
MUTED_STRENGTH = 0.68

#: The three rule tones' shares when a style names none (the sheet's own values): the AD's
#: hair 14 / mid 24 / head 62 (ad-1 §system). A style's `tokens.rule` overrides them.
RULE_SHARES = {"hair": 0.14, "mid": 0.24, "head": 0.62}


def rule_slots(type_colour: str, ground: str, shares: dict[str, float]) -> dict[str, str]:
    """The three rule tones over one ground: the page's own type at hair/mid/head share.

    The plan states the resolved colours, so a critic measures the same pixel a reader sees
    and the reader never mixes two colours (the two-ground precedent, ADR-0088 §6c).
    """
    return {
        tone: mix(ground, type_colour, shares.get(tone, share))
        for tone, share in RULE_SHARES.items()
    }


def muted_ink(ink: str, ground: str) -> str:
    """The ink muted over its ground, as the browser would composite it, above the floor.

    The plan states this colour instead of leaving the reader to derive it, so a critic can
    measure the muted type a reader actually sees. `Page.svelte` uses the stated colour on
    the paper and `muted_stock` on a stock. The strength starts at `MUTED_STRENGTH` and
    steps up until the mute clears 4.5:1 on this ground: Daylight's sand needs more ink
    than the cream sheet does, and a mute that fails the floor is not a mute, it is a
    defect (ADR-0088 §6c).
    """
    for step in range(round(MUTED_STRENGTH * 100), 100, 2):
        share = step / 100
        colour = mix(ground, ink, share)
        if contrast_ratio(colour, ground) >= 4.5:
            return colour
    return ink


def palette_for_look(style: Style, look: Look) -> Palette:
    """The colours one named Look prints in; a page may name its own department."""
    tokens = style.tokens.colours
    shares = style.tokens.rule or RULE_SHARES
    paper = look.paper or tokens.get("paper", "#ffffff")
    ink = tokens.get("ink", "#000000")
    mat = mount_tint(paper, look.accent_paper or look.accent, look.ink)
    return Palette(
        stock=look.stock,
        accent=look.accent,
        accent_paper=look.accent_paper or look.accent,
        paper=paper,
        ink=ink,
        chalk=look.ink,
        soft=muted_ink(ink, paper),
        muted_stock=muted_ink(look.ink, look.stock),
        mat=mat,
        mat_stock=mount_tint(look.stock, look.accent, look.ink),
        **{
            f"{tone}{suffix}": colour
            for suffix, ground, ink in (
                ("", paper, ink),
                ("_stock", look.stock, look.ink),
            )
            for tone, colour in rule_slots(ink, ground, shares).items()
        },
    )


def palette(style: Style) -> Palette:
    """The colours the edition prints in, resolved ONCE from the reader's Look (§2.10).

    A department may override one page; the plan still states every colour it draws.
    """
    look = style.chosen_look()
    if look is not None:
        return palette_for_look(style, look)
    tokens = style.tokens.colours
    shares = style.tokens.rule or RULE_SHARES
    option = next((o for o in style.options if o.option_id == "colour"), None)
    chosen = str(option.default).lower() if option else "none"
    accent = tokens.get(f"{chosen}-accent", tokens.get("ink", "#000000"))
    stock = tokens.get(f"{chosen}-stock", tokens.get("paper", "#ffffff"))
    paper = tokens.get("paper", "#ffffff")
    chalk = tokens.get("chalk", "#ffffff")
    return Palette(
        stock=stock,
        accent=accent,
        accent_paper=tokens.get(f"{chosen}-accent-paper", accent),
        paper=paper,
        ink=tokens.get("ink", "#000000"),
        chalk=chalk,
        soft=tokens.get("soft", tokens.get("ink", "#000000")),
        mat=mount_tint(paper, tokens.get(f"{chosen}-accent-paper", accent), chalk),
        mat_stock=mount_tint(stock, accent, chalk),
        **{
            f"{tone}{suffix}": colour
            for suffix, ground, ink in (
                ("", paper, tokens.get("ink", "#000000")),
                ("_stock", stock, chalk),
            )
            for tone, colour in rule_slots(ink, ground, shares).items()
        },
    )


__all__ = [
    "MUTED_STRENGTH",
    "RULE_SHARES",
    "muted_ink",
    "palette",
    "palette_for_look",
    "rule_slots",
]
