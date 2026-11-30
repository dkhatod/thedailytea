"""The ALSO block: a story's other members, each in its own headline.

The editor has already grouped the story and keyed every number. This module only states
the lines and measures them: one unbreakable item per member, wrapped to at most two lines
in the frame it is poured into, and one count line for what the page leaves for More.
A line carries its member's id and a `also:<principal>` group, so the judge can tell a
declared member from a story printed twice.
"""

from __future__ import annotations

from collections.abc import Mapping
from dataclasses import dataclass
from typing import Protocol

from app.curated.contracts.editorial import ALSO_PRINT_LIMIT, EditorialPlan, Feature
from app.curated.contracts.facts import ItemFacts
from app.curated.contracts.style import Style, TypeScale
from app.curated.typeset import Cut

from ..columns import Item
from ..fits import fit_words
from ..keyed import Keyed, joined, keyed
from ..pieces import block_item, gap

LABEL_BLOCK = "story-also"
MORE_BLOCK = "story-also-more"


@dataclass(frozen=True)
class MoreLineRequest:
    """A typed request for the shared More-line printer (Fronts2, flow/furniture/more_line).

    This module states what the plan owes the reader: how many members the page left out,
    their ledger key and the block that prints them. It renders nothing; the shared printer
    owns the words, the page pointer and the measure.
    """

    principal_id: str
    count: int
    ledger_key: str
    block: str = MORE_BLOCK


def more_line_request(feature: Feature) -> MoreLineRequest | None:
    """The hidden-member count the plan carries, or None when nothing is hidden."""
    if feature.also_more <= 0:
        return None
    return MoreLineRequest(
        principal_id=feature.item_id,
        count=feature.also_more,
        ledger_key=f"story.{feature.item_id}.more",
    )


#: A member's headline sets on two lines before any of its source's words are cut.
MAX_LINES = 2


class AlsoState(Protocol):
    """The part of the flow's section state the block reads; no import back to `flow`."""

    style: Style
    plan: EditorialPlan
    facts: Mapping[str, ItemFacts]
    column_width: int
    cuts: Mapping[str, Cut]
    type_scale: TypeScale


def also_items(state: AlsoState, feature: Feature) -> list[Item]:
    """The measured block, with the separator gap above it: nothing when nothing prints."""
    if not feature.also:
        return []
    lines = _member_lines(
        state.style,
        state.plan,
        state.facts,
        feature,
        width_px=state.column_width,
        cuts=state.cuts,
        type_scale=state.type_scale,
    )
    if not lines:
        return []
    # The label opens a block below the principal's tail, at the gap a block separator
    # states (the same style token the mixed stream uses). Nothing follows the block.
    return [gap(state.style.tokens.spacing_px[3]), *lines]


def _member_lines(
    style: Style,
    plan: EditorialPlan,
    facts: Mapping[str, ItemFacts],
    feature: Feature,
    *,
    width_px: int,
    cuts: Mapping[str, Cut],
    type_scale: TypeScale | None = None,
) -> list[Item]:
    """The principal's member lines and its `+N more` line, measured for this column."""
    out: list[Item] = []
    lines = feature.also[:ALSO_PRINT_LIMIT]
    for position, line in enumerate(lines):
        member = facts.get(line.item_id)
        if member is None:
            continue
        count = plan.ledger.numbers.get(f"item.{line.item_id}.source")
        length = keyed(count, line.length) if line.length else None
        label = "ALSO" if position == 0 else ""
        out.append(
            _line(
                style,
                line.headline,
                line.source,
                length,
                member.item_id,
                feature.item_id,
                label,
                width_px,
                cuts,
                type_scale,
            )
        )
        if position + 1 < len(lines):
            out.append(gap(4))
    # The hidden count travels on the plan (`Feature.also_more`) and the ledger. The line
    # itself belongs to the shared More-line furniture, not to this story block.
    return out


def _line(
    style: Style,
    headline: str,
    source: str,
    length: Keyed | None,
    item_id: str,
    principal: str,
    label: str,
    width_px: int,
    cuts: Mapping[str, Cut],
    type_scale: TypeScale | None,
) -> Item:
    """One member's line: its own words on at most two lines, then an ellipsis if cut."""
    # The renderer wraps the credit after the words and measures the lines it drew; only a
    # headline that needs a third line is cut, and every dropped word is stated by `…`.
    return fit_words(
        lambda written: _rendered_line(
            style, written, source, length, item_id, principal, label, width_px, cuts, type_scale
        ),
        headline,
        lambda item: _fits(item, width_px),
    )


def _rendered_line(
    style: Style,
    headline: str,
    source: str,
    length: Keyed | None,
    item_id: str,
    principal: str,
    label: str,
    width_px: int,
    cuts: Mapping[str, Cut],
    type_scale: TypeScale | None,
) -> Item:
    return block_item(
        style,
        LABEL_BLOCK,
        {
            "also.label": label,
            "also.line": joined([headline, source, *([length] if length else [])]),
        },
        width_px,
        cuts,
        item_id=item_id,
        group_id=f"also:{principal}",
        type_scale=type_scale,
    )


def _fits(item: Item, width_px: int) -> bool:
    """Two lines of ink inside the column: the renderer is the authority on the measure."""
    parts = [part for part in item.parts if part.type == "text"]
    return max((len(part.lines) for part in parts), default=0) <= MAX_LINES and all(
        line.width_px <= width_px for part in parts for line in part.lines
    )
