"""The rules about membership: whether the edition printed what it said it would.

`check.mjs`'s `once`, `refs`, `whole`, `reasons` and `numbers`, plus the colour and picture
rows. An item is a feature, a pairing line or a row, once; a printed page number is the page
the item is on; a full article prints every block once and in order; one note explains one
reason of its own item; the three counted facts come from the whole pool; with the colour
off nothing draws a tint; a picture that is not beside words fills its column; and a story
shows no more of its own quotations large than the paper allows (owner ruling, 14 Dec 2026).
"""

from __future__ import annotations

from app.curated.contracts.common import PROSE_KINDS
from app.curated.contracts.page_plan import Primitive
from app.curated.contracts.titles import title_key

from ..geometry import TOLERANCE_PX, Box, cell_px, column_index
from ..reading import (
    NUMBER_KEYS,
    colour_choice,
    computed_numbers,
    edition_candidates,
    edition_items,
    group_of,
    neutral,
    printed,
    sentences,
    words_of,
)
from .base import Context, RuleRow, _row

#: Page kit §5a: a picture in a column is the column's width, and narrower than this share
#: of it is only lawful when words share its lines.
PICFILL_SHARE = 0.95

#: A `refs` key that starts with this names furniture, not an item: the contents page needs
#: a page number for the rundown, which is a section and not an item.
SENTINEL = "_"


def once(ctx: Context) -> list[RuleRow]:
    """`check.mjs` `once`: each item is a feature, a pairing line or a row, once (§9)."""
    seen = printed(ctx.plan)
    required = edition_items(ctx.editorial)
    rows: list[RuleRow] = []
    for item, mark in sorted(seen.items()):
        if len(mark.groups) > 1:
            rows.append(_row("once.twice", None, item=item, groups=",".join(sorted(mark.groups))))
    missing = sorted(required - set(seen))
    if missing:
        rows.append(_row("once.missing", None, count=len(missing), item=missing[0]))
    foreign = sorted(set(seen) - required - edition_candidates(ctx.editorial))
    if foreign:
        rows.append(_row("once.foreign", None, count=len(foreign), item=foreign[0]))
    return rows


def refs(ctx: Context) -> list[RuleRow]:
    """`check.mjs` `refs`: a printed page number is the page the item is on (§9)."""
    where = {item: mark.page for item, mark in printed(ctx.plan).items()}
    rows: list[RuleRow] = []
    for page in ctx.plan.pages:
        for item, target in sorted(page.refs.items()):
            if item.startswith(SENTINEL):
                continue
            if item not in where:
                rows.append(_row("refs.unknown_item", page.n, item=item, says=target))
            elif where[item] != target:
                rows.append(
                    _row("refs.wrong_page", page.n, item=item, says=target, is_on=where[item])
                )
    return rows


def whole(ctx: Context) -> list[RuleRow]:
    """`check.mjs` `whole`: a full article prints every block once, in order (§9).

    A quote may wait for the next column while the text runs on (page kit §7.3), so the
    quote is checked for presence and the other blocks for order.
    """
    rows: list[RuleRow] = []
    for feature in ctx.editorial.features:
        if feature.mode != "full":
            continue
        facts = ctx.facts.get(feature.item_id)
        if facts is None or not facts.body:
            continue
        record = getattr(ctx.plan, "printed_bodies", {}).get(feature.item_id)
        marks: list[tuple[int, int, int, int]] = []
        for page in ctx.plan.pages:
            for box in ctx.boxes(page):
                primitive = box.primitive
                if primitive is None or primitive.item_id != feature.item_id:
                    continue
                if primitive.block_index is not None and (
                    feature.cut is None
                    or record is None
                    or (primitive.group_id or "").startswith("body:")
                ):
                    marks.append(
                        (page.n, column_index(ctx.frame, box), box.y, primitive.block_index)
                    )
        if not marks:
            continue
        here = min(page_n for page_n, _, _, _ in marks)
        printed = list(dict.fromkeys(index for _, _, _, index in sorted(marks)))
        if feature.cut is not None and record is not None:
            expected = [index for index in record.cut.block_indices if index <= record.end_block]
        else:
            expected = list(range(len(facts.body)))
        # A pull-quote may wait for the next column, and the source's own H1 heading
        # is dropped where the card already printed the title (flow.pieces).
        skipped = {
            index
            for index in expected
            if facts.body[index].kind not in PROSE_KINDS
            or facts.body[index].kind == "quote"
            or (
                facts.body[index].kind == "heading"
                and facts.body[index].text
                and title_key(facts.body[index].text) == title_key(facts.title)
            )
        }
        missing = set(expected) - set(printed) - skipped
        if missing:
            rows.append(_row("whole.missing_block", here, item=feature.item_id, count=len(missing)))
        wanted = [index for index in expected if index not in skipped]
        if [index for index in printed if index not in skipped] != wanted:
            rows.append(_row("whole.out_of_order", here, item=feature.item_id))
    return rows


def reasons(ctx: Context) -> list[RuleRow]:
    """`check.mjs` `reasons`: one note for each reason, and only its item's reasons (§9)."""
    rows: list[RuleRow] = []
    said = {feature.item_id: sentences(ctx.style, feature) for feature in ctx.editorial.features}
    notes = _notes(ctx)
    for (item, number), (page_n, said_here) in sorted(notes.items(), key=lambda pair: pair[1][0]):
        own = said.get(item or "")
        if not own:
            rows.append(_row("reasons.not_a_feature", page_n, note=number))
            continue
        if not said_here.strip():
            rows.append(_row("reasons.blank", page_n, note=number))
            continue
        hits = sum(1 for sentence in own if sentence and sentence in said_here)
        if hits != 1:
            rows.append(_row("reasons.wrong_owner", page_n, note=number, own=hits))
    for feature in ctx.editorial.features:
        wanted = len(feature.reasons)
        got = sum(1 for item, _ in notes if item == feature.item_id)
        if wanted != got:
            rows.append(_row("reasons.count", None, item=feature.item_id, want=wanted, got=got))
        if len(said[feature.item_id]) != wanted:
            rows.append(_row("reasons.no_sentence", None, item=feature.item_id))
    return rows


def _notes(ctx: Context) -> dict[tuple[str | None, int], tuple[int, str]]:
    """Each note once, by the item and the number the plan gives it, as its own words.

    One note is one finding, but it can print as several primitives — its rule, its number,
    its sentence, its `Set by:` line — so counting primitives would report one bad note
    twice. A part names its note either with the contract's `note_n` or with the group
    convention `note:<n>`, and both are read here because both are in the tree.
    """
    grouped: dict[tuple[str | None, int], tuple[int, list[str]]] = {}
    for page in ctx.plan.pages:
        for box in ctx.boxes(page):
            primitive = box.primitive
            number = _note_number(primitive) if primitive is not None else None
            if primitive is None or number is None:
                continue
            key = (primitive.item_id, number)
            seen = grouped.get(key)
            if seen is None:
                grouped[key] = (page.n, [words_of(primitive)])
            else:
                seen[1].append(words_of(primitive))
    return {key: (page_n, " ".join(parts)) for key, (page_n, parts) in grouped.items()}


def _note_number(primitive: Primitive) -> int | None:
    """Which note a primitive belongs to: the contract's field, or its `note:<n>` group."""
    if group_of(primitive) == "note":
        tail = (primitive.group_id or "").split(":", 1)[1]
        return int(tail) if tail.isdigit() else None
    return primitive.note_n


def numbers(ctx: Context) -> list[RuleRow]:
    """`check.mjs` `numbers`: a counted fact is computed from the pool, never typed (§5).

    The three lines name themselves with the plan's group convention,
    `numbers:longest`, `numbers:shortest` and `numbers:in_all`. A style that prints none
    of them is not an end panel yet, and the rule stays quiet rather than inventing a
    failure; once an `end` section is on the plan, all three must be there and right.
    """
    lines: dict[str, str] = {}
    for page in ctx.plan.pages:
        for box in ctx.boxes(page):
            if box.primitive is None or group_of(box.primitive) != "numbers":
                continue
            key = (box.primitive.group_id or "").split(":", 1)[1]
            lines[key] = f"{lines.get(key, '')} {words_of(box.primitive)}".strip()
    ends = any(page.section == "end" for page in ctx.plan.pages)
    if not lines and not ends:
        return []
    wanted = computed_numbers(ctx.editorial, ctx.facts)
    rows: list[RuleRow] = []
    for key in NUMBER_KEYS:
        if key not in lines:
            rows.append(_row("numbers.missing", None, key=key))
        elif wanted[key] and wanted[key] not in lines[key]:
            rows.append(_row("numbers.wrong", None, key=key))
    return rows


def colour(ctx: Context) -> list[RuleRow]:
    """`check.mjs` `colour`: with the colour off a page prints white, black or a grey (§6).

    Print always uses None, whatever the reader chose, so every tone must resolve to a
    neutral in the print palette. The other half is the reader's own choice: when the
    style's default is None, no page may draw a tint.
    """
    none_chosen = colour_choice(ctx.style) == "none"
    rows: list[RuleRow] = []
    for page in ctx.plan.pages:
        for box in ctx.boxes(page):
            if box.primitive is None:
                continue
            tone = box.primitive.tone
            if not neutral(getattr(ctx.plan.print_palette, tone)):
                rows.append(_row("colour.print_not_neutral", page.n, tone=tone))
            if none_chosen and not neutral(getattr(ctx.plan.palette, tone)):
                rows.append(_row("colour.tinted", page.n, tone=tone))
    return rows


def picfill(ctx: Context) -> list[RuleRow]:
    """`check.mjs` `picfill`: a picture fills its cell, unless it is beside words (§5a).

    Page kit §5a gives a picture two lawful widths. In a column it is the column's width
    and it does not change size; beside the words in a pair it is its own width. So a
    picture narrower than its column is a defect unless words share its lines to the
    right — and a picture that spans columns is a head's, which starts at its own set
    width by design and is not narrow, it is a head.

    A placeholder's own label is not the reason page kit §9 asks for, so it does not
    excuse a narrow picture: a label says what the picture is, not why it may be small.
    """
    rows: list[RuleRow] = []
    for page in ctx.plan.pages:
        boxes = ctx.boxes(page)
        for box in boxes:
            primitive = box.primitive
            if primitive is None or primitive.type != "picture":
                continue
            cell = cell_px(ctx.frame, box)
            if cell is None or box.w >= cell * PICFILL_SHARE:
                continue
            if any(
                _beside(box, other) for other in boxes if other is not box and _prints_words(other)
            ):
                continue
            rows.append(_row("picfill.narrow", page.n, w=box.w, cell_px=cell))
    return rows


def _prints_words(box: Box) -> bool:
    """Does this box print text a reader reads?"""
    return box.primitive is not None and box.primitive.type in ("text", "rows")


def quotes(ctx: Context) -> list[RuleRow]:
    """Owner ruling, 14 December 2026: no story shows more large quotations than the paper allows.

    The count is the page's and the limit is the style's (`quotes_displayed`), so a paper that
    allows three is judged by three. A display quote is a `body:{block}` group that prints a
    rule under the quotation's text: the style's `quote-block` is rule, text, rule, and a
    paragraph prints no rule at all — so the plan says which treatment a block took without
    this rule guessing at a size.

    Named limit: a style whose `quote-block` prints no rule is invisible here, because the plan
    then carries no mark of the treatment. The page kit says so beside the rule.
    """
    cap = ctx.style.quotes_displayed
    rows: list[RuleRow] = []
    for page in ctx.plan.pages:
        ruled = {
            primitive.group_id
            for primitive in page.primitives
            if primitive.type == "rule" and primitive.group_id
        }
        per_item: dict[str, set[int]] = {}
        for primitive in page.primitives:
            group = primitive.group_id or ""
            if primitive.type != "text" or primitive.kind != "quote" or group not in ruled:
                continue
            if not group.startswith("body:") or primitive.block_index is None:
                continue
            per_item.setdefault(primitive.item_id or "", set()).add(primitive.block_index)
        for item_id, blocks in sorted(per_item.items()):
            if len(blocks) > cap:
                rows.append(
                    _row("quotes.over_cap", page.n, item=item_id, shown=len(blocks), cap=cap)
                )
    return rows


def _beside(picture: Box, other: Box) -> bool:
    """Do two boxes share lines, with one to the right of the other?"""
    shared = min(picture.bottom, other.bottom) - max(picture.y, other.y)
    if shared < min(picture.h, other.h) * 0.5:
        return False
    return other.x >= picture.right - TOLERANCE_PX
