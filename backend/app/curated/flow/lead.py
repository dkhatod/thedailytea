"""The lead section: page kit §7.2's head, then the item's body poured into columns.

The lead is the one section step 1 composes, and it is the whole of the walking
skeleton: a head the server measured, and a body the server broke into lines. What the
flow reads from the style is the head block, the type roles and the column-item table;
what it reads from the facts is the lead's own words. It chooses no size, no gap and
no break of its own beyond the four spacing values page kit §7.1 fixes.
"""

from __future__ import annotations

import math
from collections.abc import Mapping

from app.curated.contracts.common import BlockKind
from app.curated.contracts.editorial import EditorialPlan
from app.curated.contracts.facts import BodyBlock, ItemFacts
from app.curated.contracts.page_plan import PagePlan, PrimitiveRole, TextLine
from app.curated.contracts.style import ColumnItem, Frame, SectionDef, Style, TypeSpec
from app.curated.typeset import Cut, break_lines

from .columns import Item
from .errors import FlowError
from .head import head_parts, leaves
from .pages import Edition, place

#: The style's column-item name for each kind of body item this flow pours (§7.3).
COLUMN_ITEM = {"line": "text_line", "heading": "heading", "quote": "quote", "gap": "gap"}

#: The kinds this flow prints. The rest are step 2's blocks, refused rather than dropped.
POURED: frozenset[BlockKind] = frozenset({"paragraph", "heading", "quote"})


def compose_lead(
    *,
    style: Style,
    plan: EditorialPlan,
    facts: Mapping[str, ItemFacts],
    cuts: Mapping[str, Cut],
    frame_id: str = "a4",
) -> PagePlan:
    """Compose the editorial plan's lead as a page plan in `frame_id`'s frame."""
    section = _section(style)
    frame = _frame(style, frame_id)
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
    head = head_parts(style, section.head_block, item, cuts, frame.content_px)
    items = _body_items(style, item, cuts, frame.columns_px[0]) if section.stream else []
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


def _body_items(
    style: Style, facts: ItemFacts, cuts: Mapping[str, Cut], measure_px: int
) -> list[Item]:
    """The lead's body as column items: lines, headings and quotes, measured (§7.3)."""
    six, twelve, twenty_four = style.tokens.spacing_px[:3]
    items: list[Item] = []
    for index, block in enumerate(facts.body):
        if block.kind == "paragraph":
            if items:
                items.append(_gap(twelve))
            items.extend(_lines(style, block, index, cuts, measure_px))
        elif block.kind in ("heading", "quote"):
            if items:
                items.append(_gap(twenty_four if block.kind == "heading" else twelve))
            items.append(_block_item(style, block, index, cuts, measure_px))
            items.append(_gap(six if block.kind == "heading" else twelve))
        else:
            raise FlowError(
                f"the lead's body holds a `{block.kind}` block: step 1 pours {sorted(POURED)}"
            )
    return items


def _lines(
    style: Style, block: BodyBlock, index: int, cuts: Mapping[str, Cut], measure_px: int
) -> list[Item]:
    """A paragraph as one item per line, so a column can break between any two lines."""
    spec, cut = _type(style, "paragraph", cuts)
    lines = break_lines(block.text, cut, spec.size_px, measure_px)
    return [
        Item(
            kind="line",
            height_px=spec.line_px,
            role="body",
            lines=(TextLine(text=line.text, width_px=math.ceil(line.width_px)),),
            block_index=index,
            first_line=number,
            whole_block_lines=len(lines),
            cut=_cut_id(style, "paragraph"),
            size_px=spec.size_px,
            line_px=spec.line_px,
        )
        for number, line in enumerate(lines)
    ]


def _block_item(
    style: Style, block: BodyBlock, index: int, cuts: Mapping[str, Cut], measure_px: int
) -> Item:
    """A heading or a quote: measured whole, because it may not break."""
    spec, cut = _type(style, block.kind, cuts)
    lines = break_lines(block.text, cut, spec.size_px, measure_px)
    rule = _rule(style, block.kind)
    return Item(
        kind="heading" if block.kind == "heading" else "quote",
        height_px=max(len(lines) * spec.line_px, rule.height_px or 0),
        role=_role(block.kind),
        lines=tuple(TextLine(text=line.text, width_px=math.ceil(line.width_px)) for line in lines),
        block_index=index,
        keep_with=rule.keep_with,
        cut=_cut_id(style, block.kind),
        size_px=spec.size_px,
        line_px=spec.line_px,
    )


def _gap(height_px: int) -> Item:
    """Space between two items. The filler drops it at a column's top and foot."""
    return Item(kind="gap", height_px=height_px)


def _role(kind: BlockKind) -> PrimitiveRole:
    """A body block's reader role. A heading is a heading; a quote and a paragraph are body."""
    return "heading" if kind == "heading" else "body"


def _rule(style: Style, kind: BlockKind) -> ColumnItem:
    """The style's §7.3 row for this item: whether it may end a column, and what it keeps."""
    name = COLUMN_ITEM["heading" if kind == "heading" else "quote"]
    for rule in style.column_items:
        if rule.item == name:
            return rule
    raise FlowError(f"the style's column_items lacks `{name}`")


def _type(style: Style, kind: BlockKind, cuts: Mapping[str, Cut]) -> tuple[TypeSpec, Cut]:
    """The type role and cut a body block kind prints in, from the style's own block."""
    spec = style.types[_type_role(style, kind)]
    return spec, cuts[style.fonts[spec.cut].metrics_id]


def _cut_id(style: Style, kind: BlockKind) -> str:
    """The cut id the reader names in `@font-face` for a body block kind."""
    spec = style.types[_type_role(style, kind)]
    return style.fonts[spec.cut].metrics_id


def _type_role(style: Style, kind: BlockKind) -> str:
    """The type role the style's block for this kind prints its text in."""
    block = style.blocks[style.body_blocks[kind]]
    for primitive in leaves(block.primitives):
        if primitive.type == "text" and primitive.style:
            return primitive.style
    raise FlowError(f"the style's block for a `{kind}` body block prints no text role")
