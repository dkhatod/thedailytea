"""Which style block a cover prints: the choice, from the data the sheet states.

A front is composed of named blocks, and *which* named block stands in a place is the style's
decision, not the composer's: a sheet that states `cover-lead-video` gets a video's credit, one
that states `cover-cast-row-type` gets the type front's quiet list rows, and a sheet that states
neither prints the plain block. Every function here answers one question and reads nothing else,
so a designer changes a paper by adding a row (`AGENTS.md`'s two proofs: change data alone and
the page changes; another front uses the same rows with data alone).
"""

from __future__ import annotations

from app.curated.contracts.facts import ItemFacts
from app.curated.contracts.style import Style

from .covers import CoverLayout


def for_kind(style: Style, block: str, item: ItemFacts) -> str:
    """The block a cover prints for this item: the kind's own when the style has one.

    A video's credit carries no length, because its still's badge prints it (§8.0), so the
    style names `<block>-video` and a style without it prints the plain block.
    """
    own_block = f"{block}-{item.kind}"
    return own_block if own_block in style.blocks else block


def lead_block(style: Style, layout: CoverLayout, lead: ItemFacts) -> str:
    """The style block that prints the lead, from the layout and, else, from the item's kind."""
    if layout.lead_block in style.blocks:
        return layout.lead_block
    return for_kind(style, "cover-lead", lead)


def type_cast(style: Style, block: str, type_front: bool) -> str:
    """The cast group's own block on a type front, when the style states one.

    A pictured front's middle act is its plate, so the list rows under the still keep the
    pictured register. A type front has no plate: its middle act is type, so its rows sit a rung
    *under* the standfirst and its label opens a department of its own (the 14 December review:
    rows within 2 px of the standfirst read as one register, and a label 24 px under the story
    read as its last line). The style names `<block>-type`; a sheet without it prints the
    pictured front's rows, so the choice is data and the pictured paper does not move.
    """
    own_block = f"{block}-type"
    return own_block if type_front and own_block in style.blocks else block
