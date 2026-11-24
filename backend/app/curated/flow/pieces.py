"""The pieces a column is poured from: a block's measured parts, as items the flow places.

Page kit §7.3 lists what a column may hold and what each may do at a column foot. This
module turns a style block's rendered parts (`blocks.render`) into those items: a paragraph
becomes one item per line, so a column can break between any two of them; a heading, a
quote, a notice card and a note are one item each, because they may not break.

The numbers — the line, the keep, whether an item may end a column — are the style's
`column_items` and the four spacing values of §7.1. Nothing here chooses a size or a gap.
"""

from __future__ import annotations

from collections.abc import Mapping, Sequence
from dataclasses import replace

from app.curated.contracts.common import BlockKind, Reason
from app.curated.contracts.editorial import EditorialPlan, Ledger, PullQuote, format_minutes
from app.curated.contracts.minutes import reader_view_minutes
from app.curated.contracts.facts import BodyBlock, ItemFacts, Picture
from app.curated.contracts.form import form_of
from app.curated.contracts.style import ColumnItem, Style, TypeScale
from app.curated.contracts.titles import title_key
from app.curated.typeset import Cut

from .block_layout import height_of, render
from .blocks import BlockContext, Part, Slots
from .columns import Item
from .errors import FlowError
from .keyed import Keyed, keyed

# Re-exported: `book`, `breather`, `program` and `compose_page` read the picture helpers
# from here, and two in-flight lane patches touch those modules this week (r11 merge).
from .pictures import picture_aspect as picture_aspect
from .pictures import pictures_of as pictures_of
from .pictures import src_key as src_key
from .templates import BRIEF_BLOCK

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
    {"paragraph", "heading", "quote", "image", "list", "code", "divider"}
)


def body_items(
    style: Style,
    facts: ItemFacts,
    cuts: Mapping[str, Cut],
    measure_px: int,
    type_scale: TypeScale | None = None,
    drawn: set[str] | None = None,
    pull: PullQuote | None = None,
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
    """
    six, twelve, twenty_four = style.tokens.spacing_px[:3]
    # A story prints its title once on a spread. A source's article repeats its own H1 as the
    # body's first heading — with the publication year dropped and the case folded — so the
    # page would set the title a second time under the card that already printed it (the
    # owner's r9 p15: "The Secret ThinkPad Powerbutton Code..." twice). Only a heading that is
    # the title in the comparable form `contracts.titles` states is dropped; every other
    # subhead is a word the source wrote and the paper prints.
    headline = title_key(facts.title)
    items: list[Item] = []
    before_words = 0
    pending = pull
    for index, block in enumerate(facts.body):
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
                _lines(style, index, facts, cuts, measure_px, block.text, type_scale=type_scale)
            )
        elif block.kind in ("heading", "quote"):
            if block.kind == "heading" and block.text and title_key(block.text) == headline:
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
    item = _block_item(style, block, pull.block, facts, cuts, measure_px, type_scale)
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
    if kind == block.kind or not lines:
        return lines
    reason = Reason(kind="limit", code="fit.block_kind_not_poured", params={"kind": block.kind})
    return [replace(lines[0], finding=reason), *lines[1:]]


def _first_use(drawn: set[str] | None, picture: Picture) -> bool:
    """Whether this is the first time the paper draws this file, and note that it is."""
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
        keep_with=keep_with,
        parts=tuple(parts),
        item_id=item_id,
        group_id=group_id,
        note_n=note_n,
    )


def column_item(style: Style, kind: str, height_px: int | None = None) -> Item:
    """A bare item with the style's §7.3 row applied: whether it may end a column, its keep."""
    rule = _rule(style, kind)
    return Item(
        kind="box",
        height_px=height_px if height_px is not None else (rule.height_px or 0),
        keep_with=rule.keep_with,
    )


def _description(facts: ItemFacts) -> str:
    """The source's own first sentence, for a video that states no deck.

    A video's facts hold no deck, so the `watch` head prints the opening sentence of the
    source's own description instead of an empty line (page kit §5, the owner's decision of
    16 November). One sentence, cut at the first full stop, question mark or exclamation, and
    no word the source did not write.
    """
    paragraph = next(
        (block.text for block in facts.body if block.kind == "paragraph" and block.text), ""
    )
    text = " ".join(paragraph.split())
    for end in (". ", "? ", "! "):
        at = text.find(end)
        if at >= 0:
            return text[: at + 1]
    return text


def _source_key(facts: ItemFacts) -> str:
    """The ledger key of an item's stated length, the number `length_label` prints."""
    return f"item.{facts.item_id}.source"


def length_label(style: Style, facts: ItemFacts, ledger: Ledger | None = None) -> Keyed:
    """`16 min read`, in the paper's own words for the unit (page kit §4).

    The words print the source's own stated length, so they carry that item's
    `item.<id>.source` key when the plan has a ledger (ADR amendment 10 §1).
    """
    if facts.length is None or facts.unrecoverable is not None:
        # A short entry has no reading length: the owner's 23 November ruling. Its one
        # sentence and pointer are the whole entry, wherever the row prints.
        return Keyed("")
    value = format_minutes(facts.length.value)
    if not value:
        return Keyed("")
    words = style.labels.get(f"length.{facts.length.unit}", "{n}")
    text = words.replace("{n}", value)
    number = ledger.numbers.get(_source_key(facts)) if ledger is not None else None
    return keyed(number, text)


def reader_view_words(facts: ItemFacts, ledger: Ledger | None = None) -> Keyed:
    """`N min more in Reader View`, only for a read item whose remainder is a minute.

    The number is the item's `.more` key, not its source length: a watch or listen item
    has no remainder key at all (decision 46). Without a ledger there is no printed
    cost to subtract, so no figure is invented.
    """
    if ledger is None or facts.length is None or facts.length.unit != "read":
        return Keyed("")
    number = ledger.numbers.get(f"item.{facts.item_id}.more")
    if number is None:
        return Keyed("")
    minutes = reader_view_minutes(number.value)
    if minutes < 1:
        # The line keeps its place at the foot of the opening, but states no figure.
        return Keyed("Continues in the reader view.")
    return keyed(number, f"{minutes} min more in Reader View")


def item_words(
    style: Style, facts: ItemFacts, ledger: Ledger | None = None
) -> dict[str, str | Keyed]:
    """The slots a block names about an item, from the item's facts (page kit §5).

    A commerce row names its form in the creator slot: the editor keeps a deals post out
    of the features, so the printed row must say what kind of thing it is.
    """
    creator = facts.creator.name
    if form_of(facts) == "commerce":
        label = style.labels.get("form.commerce", "Deals")
        creator = f"{label} · {creator}"
    return {
        "item.title": facts.title,
        "item.creator": creator,
        "item.outlet": facts.outlet or "",
        "item.deck": facts.deck or "",
        "item.description": _description(facts),
        "item.series": facts.series or "",
        "item.length": length_label(style, facts, ledger),
        "item.when": facts.when.at.date().isoformat() if facts.when else "",
        "item.time": facts.when.at.strftime("%H:%M") if facts.when else "",
        "item.episode": str(facts.episode) if facts.episode is not None else "",
        "item.of": str(facts.of) if facts.of is not None else "",
        "item.place": facts.place or "",
        "item.brief": facts.deck or _description(facts),
        "item.source": facts.outlet or facts.creator.name,
    }


def printed_length(
    style: Style, plan: EditorialPlan, facts: ItemFacts, *, short: bool = False
) -> Keyed:
    """An item's stated slot, priced by the settled ledger when it has one.

    A reading item's cost is the words this edition prints; the source's own length
    is a separate ledger key. A watch or listen item has no printed cost, so it keeps
    its stated length (ADR amendment 10 §1).

    The words and their key come from one ledger value, so the piece never prints a
    number that a later pass has to match to a key by parsing the text. `short` is the back
    page's register — a list says `4 min`, where an article's head says `4 min read` — and
    the number and its key are the same either way.
    """
    if facts.unrecoverable is not None:
        return length_label(style, facts, plan.ledger)  # the one short-entry rule
    ledger = plan.ledger
    key = f"item.{facts.item_id}.printed"
    more = f"item.{facts.item_id}.more"
    if ledger is not None and key in ledger.numbers and more in ledger.numbers:
        number = ledger.number(key)
        value = format_minutes(number.value)
        if not value:
            return Keyed("")
        return keyed(number, f"{value} min" if short else f"{value} min read")
    return _short_length(style, facts, ledger) if short else length_label(style, facts, ledger)


def _short_length(style: Style, facts: ItemFacts, ledger: Ledger | None) -> Keyed:
    """`4 min`: the same stated length without its unit clause, for a list's right column."""
    if facts.length is None:
        return Keyed("")
    value = format_minutes(facts.length.value)
    if not value:
        return Keyed("")
    words = style.labels.get("length.short", "{n} min")
    number = ledger.numbers.get(_source_key(facts)) if ledger is not None else None
    return keyed(number, words.replace("{n}", value))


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
) -> Item:
    """Render a style block and wrap it as one item the flow may place."""
    parts = render(
        style,
        block_name,
        BlockContext(
            values=values,
            item=item,
            scale=scale,
            type_scale=type_scale or TypeScale(),
        ),
        w_px,
        cuts,
    )
    if not parts:
        raise FlowError(f"the block `{block_name}` rendered nothing at {w_px} px")
    return box_of(
        parts,
        keep_with=keep_with,
        item_id=item_id,
        group_id=group_id,
        note_n=note_n,
        block_index=block_index,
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
) -> list[Item]:
    """A block's words as one item per line, so a column can break between any two lines.

    `kind` chooses the style's block; `block_kind` is the source's own kind, stamped on the
    primitive so the critic can read a `code` sample as code rather than as prose that leaked
    raw markup (`critic.rules.text.junk`).
    """
    parts = render(
        style,
        style.body_blocks[kind],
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
            height_px=printed.line_px,
            role="body",
            lines=(line,),
            block_index=index,
            block_kind=block_kind,
            first_line=number,
            whole_block_lines=len(printed.lines),
            cut=printed.cut,
            size_px=printed.size_px,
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
    return box_of(
        parts,
        item_id=facts.item_id,
        group_id=f"body:{index}",
        block_index=index,
    )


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
        group_id=f"body:{index}",
        block_index=index,
        type_scale=type_scale,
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
