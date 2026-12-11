"""The pieces a column is poured from: a block's measured parts, as items the flow places.

Page kit §7.3 lists what a column may hold and what each may do at a column foot. This
module turns a style block's rendered parts (`blocks.render`) into those items: a paragraph
becomes one item per line, so a column can break between any two of them; a heading, a
quote, a notice card and a note are one item each, because they may not break.

The numbers — the line, the keep, whether an item may end a column — are the style's
`column_items` and the four spacing values of §7.1. Nothing here chooses a size or a gap.
"""

from __future__ import annotations

__all__ = [
    "item_words",
    "length_label",
    "printed_length",
    "reader_view_words",
]


from collections.abc import Mapping, Sequence
from dataclasses import replace

from app.curated.contracts.common import BlockKind, Reason
from app.curated.contracts.editorial import (
    LedgerNumber,
    PullQuote,
)
from app.curated.contracts.facts import BodyBlock, ItemFacts, Picture
from app.curated.contracts.picture_facts import of
from app.curated.contracts.style import ColumnItem, Style, TypeScale
from app.curated.contracts.titles import title_key
from app.curated.typeset import Cut

from .block_layout import height_of, render
from .blocks import BlockContext, Part, Slots
from .columns import Item
from .errors import FlowError

# Re-exported: existing flow modules read the length labels from `pieces`.
from .item_lengths import item_words as item_words
from .item_lengths import length_label as length_label
from .item_lengths import printed_length as printed_length
from .item_lengths import printed_length_of_cut as printed_length_of_cut
from .item_lengths import reader_view_words as reader_view_words

# Re-exported: `book`, `breather`, `program` and `compose_page` read the picture helpers
# from here, and two in-flight lane patches touch those modules this week (r11 merge).
from .picture_moves import apply_treatment
from .pictures import picture_aspect as picture_aspect
from .pictures import pictures_of as pictures_of
from .pictures import src_key as src_key
from .table_part import table_items
from .templates import BRIEF_BLOCK
from .write import _pixel

#: The style's column-item name for each kind of item the flow pours (page kit §7.3).
COLUMN_ITEM = {
    "line": "text_line",
    "heading": "heading",
    "quote": "quote",
    "picture": "picture",
    "note": "note",
    "pairing": "pairing",
    "row": "rundown_row",
    "group": "group_name",
    "gap": "gap",
}

#: The kinds this flow prints. A kind it does not know is printed as body text with a
#: structured finding, never refused: a real paper may carry a block nobody planned for
#: (`fit.block_kind_not_poured`).
POURED: frozenset[BlockKind] = frozenset(
    {"paragraph", "heading", "quote", "image", "list", "code", "divider", "table"}
)


#: A quotation mark is not a letter: the reader's first-letter cap would set the quote large
#: and hang the paragraph. A paragraph that opens on one takes no initial (F3, ruling 5).
OPENING_QUOTES = frozenset({"\u201c", "\u2018", '"', "'"})


def body_items(
    style: Style,
    facts: ItemFacts,
    cuts: Mapping[str, Cut],
    measure_px: int,
    type_scale: TypeScale | None = None,
    drawn: set[str] | None = None,
    pull: PullQuote | None = None,
    drop_cap: bool = False,
    start_block: int = 0,
    inline_quotes: tuple[int, ...] = (),
) -> list[Item]:
    """The item's body as column items: lines, headings and quotes, measured (§7.3).

    `drawn` is the picture addresses the paper has already printed: a body image whose file
    is already on a page prints its words without it (the owner's rule, 17 November: a
    picture appears once, and a continuation uses the item's second picture or none). It is
    carried by the caller and grows as this body takes its pictures, so one body never draws
    one file twice either.

    `pull` is the article's own quotation the editor set large for the reader (owner
    decision 23b), as a character span into the block it came from, and `pull.at_words` is
    where it lands: the first block boundary at or after that many body words. It is a
    `quote-block` item like any other, so the pour needs no new rule to place it — and the
    block it quotes still prints where the source set it (the print precedent for a
    pull-quote). An `in_place` pull-quote prints where it already stands, and nothing repeats.

    `inline_quotes` is the block indices the editor decided print in the reading measure
    instead of as display quotes (`contracts.quote_display`). Empty on every other caller: a
    plan that states no decision prints every quote block the way this paper always did.
    """
    six, twelve, twenty_four = style.tokens.spacing_px[:3]
    # The initial opens the story or prints nowhere: only the first body paragraph may take
    # one, and a paragraph that opens on a quotation mark takes none (the reader's
    # first-letter would cap the quote). A later paragraph never carries the cap (D3).
    first = next(
        (
            index
            for index, block in enumerate(facts.body)
            if index >= start_block and block.kind == "paragraph" and block.text
        ),
        None,
    )
    cap_index = None
    if drop_cap and first is not None:
        opening = (facts.body[first].text or "").lstrip()[:1]
        cap_index = first if opening not in OPENING_QUOTES else None
    # A story prints its title once on a spread. A source's article repeats its own H1 as the
    # body's first heading — with the publication year dropped and the case folded — so the
    # page would set the title a second time under the card that already printed it (the
    # owner's r9 p15: "The Secret ThinkPad Powerbutton Code..." twice). Only a heading that is
    # the title in the comparable form `contracts.titles` states is dropped; every other
    # subhead is a word the source wrote and the paper prints.
    headline = title_key(facts.title)
    items: list[Item] = []
    before_words = 0
    # A shorter printed body may end before the editor's pull-quote block. A quote
    # whose source block does not print is not a quote the reader can verify.
    pending = pull if pull is not None and pull.block < len(facts.body) else None
    for index, block in enumerate(facts.body):
        if index < start_block:
            continue
        if pending is not None and before_words >= pending.at_words:
            items.extend(_pull_quote_items(style, pending, facts, cuts, measure_px, type_scale))
            pending = None
        before_words += (
            block.words
            if block.words is not None
            else len(block.text.split() if block.text else "")
        )
        # An author break carries one body line of air on each side, so it reads as a
        # section opening and not as a stray mark between two crowded paragraphs.
        before = twenty_four if index and facts.body[index - 1].kind == "divider" else twelve
        if block.kind == "paragraph":
            if items:
                items.append(gap(before))
            items.extend(
                _lines(
                    style,
                    index,
                    facts,
                    cuts,
                    measure_px,
                    block.text,
                    type_scale=type_scale,
                    block_kind=block.kind,
                    block_name="body-dropcap" if index == cap_index else None,
                )
            )
        elif block.kind in ("heading", "quote"):
            if block.kind == "heading" and block.text and title_key(block.text) == headline:
                continue
            if block.kind == "quote" and index in inline_quotes:
                # Owner ruling, 14 December 2026: a story sets at most the knob's number of its
                # own quotations large. The rest is still the author's words, at the reading
                # measure, under a paragraph's gap, with no rule and no display size.
                if items:
                    items.append(gap(before))
                items.extend(
                    _lines(
                        style,
                        index,
                        facts,
                        cuts,
                        measure_px,
                        block.text,
                        "paragraph",
                        type_scale,
                        block_kind="quote",
                    )
                )
                continue
            if items:
                items.append(gap(twenty_four if block.kind == "heading" else before))
            items.append(_block_item(style, block, index, facts, cuts, measure_px, type_scale))
            # Owner decision 23(c): an author's subhead gets display type and AIR. The air
            # ABOVE stays the style's 24 px (it separates the head from the paragraph it
            # answers); the air BELOW grows from 6 px to 12 px, so the head binds to the
            # column that follows and does not crowd its own last line (mockup
            # `paged-feature.html` `.cols h2{margin:15px 0 5px}` = 0.43em below the body).
            # Measured as one step: the 6 open days' page delta is in the Direction5 report.
            items.append(gap(twelve))
        elif block.kind == "list":
            # A source's list prints its items one under another at the body size, 6 px apart
            # and under a 12 px gap: the engine may not drop what a source wrote (flow.js
            # reads paragraphs, headings and quotes only, and a real day's body holds lists).
            if not block.items:
                continue
            if items:
                items.append(gap(before))
            for number, entry in enumerate(block.items):
                if number:
                    items.append(gap(six))
                items.extend(
                    _lines(
                        style,
                        index,
                        facts,
                        cuts,
                        measure_px,
                        entry,
                        "list",
                        type_scale,
                    )
                )
        elif block.kind == "code":
            # A snippet is text: at the measure, in the style's `code` role, broken and never
            # cut. A style that names no `code` block prints the words in the body face and
            # says so, rather than refusing the day (DK0368's real paper, round 14).
            if not block.text:
                continue
            if items:
                items.append(gap(before))
            items.extend(_described_lines(style, block, index, facts, cuts, measure_px, type_scale))
        elif block.kind == "divider":
            # Facts own the edge rule. The flow asserts it instead of collapsing a
            # second time: a divider that reaches here at a column edge is a fact bug.
            assert 0 < index < len(facts.body) - 1, "facts must collapse edge dividers"  # noqa: S101
            assert facts.body[index - 1].kind != "divider", "facts must merge adjacent dividers"  # noqa: S101
            assert any(  # noqa: S101
                later.text or later.items or later.picture is not None
                for later in facts.body[index + 1 :]
            ), "facts must not leave a trailing divider"
            if items:
                items.append(gap(twenty_four))
            items.append(_divider_item(style, index, facts, cuts, measure_px, type_scale))
        elif block.kind == "table":
            # A ruled table: its own measure, its own chunks when it runs past
            # a chunk height (header repeated). Never its words as prose.
            if items:
                items.append(gap(before))
            items.extend(
                table_items(style, block, index, facts, cuts, measure_px, type_scale)
            )
        elif block.kind == "image":
            # §5a, "In a column": the picture is the column's width and keeps its aspect. A
            # real day's body carries them, often with no size stated, and a paper that
            # refuses the day over one is a paper nobody can read.
            if block.picture is not None and _first_use(drawn, block.picture):
                if before == twenty_four:
                    items.append(gap(before))
                items.append(_image_item(style, block, index, facts, cuts, measure_px, type_scale))
            elif block.text:
                # The file is already on a page: its words print, the picture does not.
                if items:
                    items.append(gap(before))
                items.extend(
                    _described_lines(style, block, index, facts, cuts, measure_px, type_scale)
                )
        elif block.text:
            # A kind nobody planned for: print what the source wrote, in the body face, and
            # record why. Losing the words or refusing the paper are both worse.
            if items:
                items.append(gap(before))
            items.extend(_described_lines(style, block, index, facts, cuts, measure_px, type_scale))
    if pending is not None:
        items.extend(_pull_quote_items(style, pending, facts, cuts, measure_px, type_scale))
    return items


def _pull_quote_items(
    style: Style,
    pull: PullQuote,
    facts: ItemFacts,
    cuts: Mapping[str, Cut],
    measure_px: int,
    type_scale: TypeScale | None,
) -> list[Item]:
    """The pull-quote as a column item: the style's `quote` block, with air above and below.

    Its words are the article's own, verbatim: the span the editor measured is sliced out of
    the block it names, so the paper sets no line it was not given and writes no attribution
    the article did not state. The block is the same one an in-place quote prints, so the
    pour needs no new rule.
    """
    twelve, twenty_four = style.tokens.spacing_px[1], style.tokens.spacing_px[2]
    source = facts.body[pull.block]
    text = (source.text or "")[pull.begin : pull.end]
    block = BodyBlock(kind="quote", text=text, by=source.by or "", words=len(text.split()))
    item = _block_item(
        style,
        block,
        pull.block,
        facts,
        cuts,
        measure_px,
        type_scale,
        group=f"pull:{pull.block}",
    )
    # The pull quote's top rule is the page's one accent (ADR-0113 §2): the block states
    # `head` for an in-place quote, and this renderer lifts it to the page's token. The
    # second (hair) rule stays the paper's quiet hairline.
    item = replace(
        item,
        parts=tuple(
            replace(part, tone="accent") if part.type == "rule" and part.tone == "head" else part
            for part in item.parts
        ),
    )
    return [gap(twenty_four), item, gap(twelve)]


def _described_lines(
    style: Style,
    block: BodyBlock,
    index: int,
    facts: ItemFacts,
    cuts: Mapping[str, Cut],
    measure_px: int,
    type_scale: TypeScale | None,
) -> list[Item]:
    """A block's words as lines, in its own role when the style has one, else in the body's.

    The first line's first part carries the reason the page prints the words this way, so the
    critic and the reader can see that the block kind is not one the paper sets.
    """
    kind: BlockKind = block.kind if block.kind in style.body_blocks else "paragraph"
    lines = _lines(
        style,
        index,
        facts,
        cuts,
        measure_px,
        block.text,
        kind,
        type_scale,
        block_kind=block.kind,
    )
    if block.kind == "image" and lines:
        lines = [replace(line, group_id=f"caption:{index}") for line in lines]
    if kind == block.kind or not lines:
        return lines
    reason = Reason(kind="limit", code="fit.block_kind_not_poured", params={"kind": block.kind})
    return [replace(lines[0], finding=reason), *lines[1:]]


def _first_use(drawn: set[str] | None, picture: Picture) -> bool:
    """Whether this is the first time the paper draws this file, and note that it is."""
    if of(picture).affordance.refusal is not None:
        # `facts_for` already said this file cannot print; the body falls back to
        # its words, never to an empty picture box.
        return False
    if drawn is None:
        return True
    key = src_key(picture.url)
    if key in drawn:
        return False
    drawn.add(key)
    return True


def gap(height_px: int) -> Item:
    """Space between two items. The filler drops it at a column's top and foot."""
    return Item(kind="gap", height_px=height_px)


def box_of(
    parts: Sequence[Part],
    *,
    kind: str = "box",
    keep_with: int = 0,
    item_id: str | None = None,
    group_id: str | None = None,
    note_n: int | None = None,
    block_index: int | None = None,
    block_kind: BlockKind | None = None,
    rows: Sequence[str] = (),
) -> Item:
    """One unbreakable item: a heading, a quote, a card, a note, a pairing."""
    first = parts[0]
    return Item(
        kind="heading" if kind == "heading" else "quote" if kind == "quote" else "box",
        height_px=height_of(parts),
        role=first.role,
        tone=first.tone,
        cut=first.cut,
        size_px=first.size_px,
        line_px=first.line_px,
        block_index=block_index,
        block_kind=block_kind,
        keep_with=keep_with,
        parts=tuple(parts),
        item_id=item_id,
        group_id=group_id,
        note_n=note_n,
    )


def short_entry_block(item: ItemFacts | None, block: str) -> str:
    """The row a short entry prints in, wherever it lands (facts owns the sentence).

    `facts.page_frame` records why an unrecoverable body is a notice; its one sentence and
    reader-facing pointer are already in `ItemFacts.deck`. A row that prints such an item uses
    the style's brief row, the same one the desk templates use, so the reader sees the same
    considered entry in an also-list, the rundown or a desk. No other item's block changes.
    """
    return BRIEF_BLOCK if item is not None and item.unrecoverable is not None else block


def block_item(
    style: Style,
    block_name: str,
    values: Slots,
    w_px: int,
    cuts: Mapping[str, Cut],
    *,
    item: ItemFacts | None = None,
    keep_with: int = 0,
    item_id: str | None = None,
    group_id: str | None = None,
    note_n: int | None = None,
    block_index: int | None = None,
    rows: Sequence[str] = (),
    scale: float = 0.0,
    type_scale: TypeScale | None = None,
    part_group: str | None = None,
    credit_group: str | None = None,
    block_kind: BlockKind | None = None,
    numbers: tuple[LedgerNumber, ...] = (),
    box_h_px: int = 0,
) -> Item:
    """Render a style block and wrap it as one item the flow may place.

    `box_h_px` is the height of the box the block stands in, when the caller states one: a picture
    that says `fill` takes that box's proportion and the rendition is chosen to hold it.
    """
    parts = render(
        style,
        block_name,
        BlockContext(
            values=values,
            item=item,
            scale=scale,
            type_scale=type_scale or TypeScale(),
            box_h_px=box_h_px,
        ),
        w_px,
        cuts,
    )
    if not parts:
        raise FlowError(f"the block `{block_name}` rendered nothing at {w_px} px")
    if part_group or credit_group or numbers:
        parts = tuple(
            replace(
                part,
                numbers=numbers or part.numbers,
                group_id=credit_group
                if credit_group is not None and part.role == "credit"
                else part_group or part.group_id,
            )
            for part in parts
        )
    return box_of(
        parts,
        keep_with=keep_with,
        item_id=item_id,
        group_id=group_id,
        note_n=note_n,
        block_index=block_index,
        block_kind=block_kind,
    )


def _lines(
    style: Style,
    index: int,
    facts: ItemFacts,
    cuts: Mapping[str, Cut],
    measure_px: int,
    text: str,
    kind: BlockKind = "paragraph",
    type_scale: TypeScale | None = None,
    *,
    block_kind: BlockKind | None = None,
    block_name: str | None = None,
) -> list[Item]:
    """A block's words as one item per line, so a column can break between any two lines.

    `kind` chooses the style's block; `block_kind` is the source's own kind, stamped on the
    primitive so the critic can read a `code` sample as code rather than as prose that leaked
    raw markup (`critic.rules.text.junk`).
    """
    parts = render(
        style,
        block_name or style.body_blocks[kind],
        BlockContext(
            values={"block.text": text, "block.by": ""},
            item=facts,
            type_scale=type_scale or TypeScale(),
        ),
        measure_px,
        cuts,
    )
    printed = next((part for part in parts if part.type == "text"), None)
    if printed is None:
        raise FlowError("the paragraph block printed no text")
    return [
        Item(
            kind="line",
            height_px=_pixel(printed.line_px),
            role="body",
            lines=(line,),
            block_index=index,
            block_kind=block_kind,
            first_line=number,
            whole_block_lines=len(printed.lines),
            cut=printed.cut,
            size_px=printed.size_px,
            initial_lines=printed.initial_lines if number == 0 else None,
            initial_text=printed.initial_text if number == 0 else None,
            initial_w_px=printed.initial_w_px if number == 0 else None,
            initial_font_px=printed.initial_font_px if number == 0 else None,
            line_px=printed.line_px,
            tone=printed.tone,
            item_id=facts.item_id,
            group_id=f"body:{index}",
            glyphs=printed.glyphs,
        )
        for number, line in enumerate(printed.lines)
    ]


def _image_item(
    style: Style,
    block: BodyBlock,
    index: int,
    facts: ItemFacts,
    cuts: Mapping[str, Cut],
    measure_px: int,
    type_scale: TypeScale | None = None,
) -> Item:
    """One picture from the body, at the column's width (§5a, §7.3).

    The style's own block for an image prints it when the style has one; a style that maps
    images to a block with no picture (a paragraph block) still composes: the picture is
    drawn by the block the article's stream opens with, which is the style's column picture.
    """
    name = style.body_blocks.get("image")
    picture = block.picture
    parts = (
        render(
            style,
            name,
            BlockContext(
                values={"block.text": block.text, "block.by": ""},
                item=facts,
                picture=picture,
                type_scale=type_scale or TypeScale(),
            ),
            measure_px,
            cuts,
        )
        if name is not None
        else []
    )
    if not any(part.type == "picture" for part in parts):
        name = _column_picture_block(style)
        parts = render(
            style,
            name,
            BlockContext(
                values=item_words(style, facts),
                item=facts,
                picture=picture,
                type_scale=type_scale or TypeScale(),
            ),
            measure_px,
            cuts,
        )
    item = box_of(
        tuple(replace(part, group_id=f"caption:{index}") for part in parts),
        item_id=facts.item_id,
        group_id=f"caption:{index}",
        block_index=index,
        block_kind="image",
    )
    assert picture is not None  # noqa: S101 - the caller pours an image block with a picture
    return apply_treatment(item, style, facts, picture)


def _divider_item(
    style: Style,
    index: int,
    facts: ItemFacts,
    cuts: Mapping[str, Cut],
    measure_px: int,
    type_scale: TypeScale | None = None,
) -> Item:
    """The Look's author-break ornament: three accent stars, never a picture.

    It is a style block of existing text parts, so the reader draws it with the primitives
    already in the plan and no frontend change is needed. The style states the gap above
    it; `body_items` states the gap below it from the same spacing token.
    """
    parts = render(
        style,
        style.body_blocks["divider"],
        BlockContext(values={}, item=facts, type_scale=type_scale or TypeScale()),
        measure_px,
        cuts,
    )
    return box_of(
        parts,
        item_id=facts.item_id,
        group_id=f"body:{index}",
        block_index=index,
    )


def _column_picture_block(style: Style) -> str:
    """The block the paper draws a picture in a column with: the article's opening card."""
    section = style.sections.get("article")
    if section is not None and section.card_block is not None:
        return section.card_block
    raise FlowError("the style has no column picture: it maps no `image` body block")


def _block_item(
    style: Style,
    block: BodyBlock,
    index: int,
    facts: ItemFacts,
    cuts: Mapping[str, Cut],
    measure_px: int,
    type_scale: TypeScale | None = None,
    group: str | None = None,
) -> Item:
    """A heading or a quote: measured whole, because it may not break."""
    rule = _rule(style, "heading" if block.kind == "heading" else "quote")
    return block_item(
        style,
        style.body_blocks[block.kind],
        {"block.text": block.text, "block.by": block.by or ""},
        measure_px,
        cuts,
        item=facts,
        keep_with=rule.keep_with,
        item_id=facts.item_id,
        group_id=group or f"body:{index}",
        block_index=index,
        block_kind=block.kind,
        type_scale=type_scale,
        part_group=group or f"body:{index}",
        credit_group=f"quote-by:{index}" if block.kind == "quote" else None,
    )


def _rule(style: Style, kind: str) -> ColumnItem:
    """The style's §7.3 row for this item: what it keeps, and whether it may end a column."""
    return column_rule(style, COLUMN_ITEM[kind])


def column_rule(style: Style, item: str) -> ColumnItem:
    """The style's §7.3 row for a column item the style names (`text_line`, `title_block`)."""
    for rule in style.column_items:
        if rule.item == item:
            return rule
    raise FlowError(f"the style's column_items lacks `{item}`")


def part_words(part: Part) -> str:
    """The words a part prints, its wrapped lines joined as the text they were broken from.

    A line the typesetter broke at a hyphen rejoins without the space it was broken at, so a
    title that wrapped is the title the facts state.
    """
    words = ""
    for line in part.lines:
        words += line.text if words.endswith("-") else f" {line.text}"
    return words.strip()


def quote_of(item: ItemFacts):
    """The item's first pull-quote, or None: the poster anchor's source words.

    A poster sets the source's own sentence at display scale, framed by rules. It takes the
    item's own quote block, attribution and all: the page never composes a line it was not
    given (100% source words).
    """
    return next((block for block in item.body if block.kind == "quote"), None)
