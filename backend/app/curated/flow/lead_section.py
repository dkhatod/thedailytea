"""The lead section: page kit §7.2's head, then the item's body poured into columns.

Step 1 built this section by hand, with its own head resolver and its own body builder.
Step 2 hands both to the block renderer and the item factory: the head is the style's
`lead-head` block rendered at the content width, and the body is `pieces.body_items`. What
is left here is the section's own decisions — which frame, which block, which words.
"""

from __future__ import annotations

from collections.abc import Mapping

from app.curated.contracts.editorial import EditorialPlan
from app.curated.contracts.facts import ItemFacts
from app.curated.contracts.page_plan import PagePlan
from app.curated.contracts.style import Frame, SectionDef, Style
from app.curated.typeset import Cut

from .block_parts import BlockContext
from .column_items import body_items, item_words
from .measure.block_layout import render
from .pages.column_pour import Edition, place
from .placement_errors import FlowError
from .versions import require_current_inputs


def compose_lead(
    *,
    style: Style,
    plan: EditorialPlan,
    facts: Mapping[str, ItemFacts],
    cuts: Mapping[str, Cut],
    frame_id: str = "a4",
) -> PagePlan:
    """Compose the editorial plan's lead as a page plan in `frame_id`'s frame."""
    require_current_inputs(style, plan, facts)
    section = _section(style)
    frame = _frame(style, frame_id)
    if plan.lead is None:
        raise FlowError("a rundown edition has no lead for this composer (§8.0)")
    item = facts.get(plan.lead)
    if item is None:
        raise FlowError(f"the editorial plan's lead `{plan.lead}` is not in the facts")
    feature = next((f for f in plan.features if f.item_id == plan.lead), None)
    if feature is None:
        raise FlowError(f"the lead `{plan.lead}` is not one of the features")
    if feature.mode != "full":
        raise FlowError(f"step 1 pours a lead printed in full, not a `{feature.mode}` lead")
    if section.head_block is None:
        raise FlowError(f"the `{section.section_id}` section has no head block")
    head = render(
        style,
        section.head_block,
        BlockContext(values=item_words(style, item), item=item),
        frame.content_px,
        cuts,
    )
    inline = feature.quotes.inline if feature.quotes is not None else ()
    items = (
        body_items(style, item, cuts, frame.columns_px[0], inline_quotes=inline)
        if section.stream
        else []
    )
    return place(
        style=style,
        frame=frame,
        head=head,
        items=items,
        cuts=cuts,
        edition=Edition(edition_id=plan.edition_id, section=section.section_id, item_id=plan.lead),
    )


def _section(style: Style) -> SectionDef:
    """The lead's section, which page kit §7.2 names and the style's page order prints."""
    section = style.sections.get("lead")
    if section is None:
        raise FlowError("the style has no `lead` section for the editorial plan's lead")
    return section


def _frame(style: Style, frame_id: str) -> Frame:
    """The frame this page plan is composed for (§2.7). The reader never re-composes."""
    frame = next((f for f in style.frames if f.frame_id == frame_id), None)
    if frame is None:
        raise FlowError(f"the style has no frame `{frame_id}`")
    return frame
