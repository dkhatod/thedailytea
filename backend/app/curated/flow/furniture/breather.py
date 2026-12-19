"""The edition's one page of air: a rest the editor earned, printed as a page (§2c).

The editor decides THAT the day needs a rest and states the cause and its slot in `plan.art`;
this module decides WHAT the page prints and where it sits. It prints one picture from the
rest's own run, or one of that run's own quotes when no still is left, never both and never any
body text: a page of air with text on it is a page of text (amendment 11 §2c, the owner's
bold-moves sheet, move C).

The page's words are the paper's own furniture — the air label — and the source's own caption,
credit and quote. Nothing here writes a sentence.
"""

from __future__ import annotations

from collections.abc import Mapping, Sequence
from dataclasses import replace

from app.curated.contracts.editorial import QUOTE_MAX_WORDS, QUOTE_MIN_WORDS, EditorialPlan, TextRun
from app.curated.contracts.facts import BodyBlock, ItemFacts, can_dominate
from app.curated.contracts.picture_facts import of
from app.curated.contracts.style import Style, TypeScale
from app.curated.typeset import Cut

from ..blocks import BleedEdge, Slots
from ..columns import Item
from ..exhibit import src_key
from ..pieces import block_item, item_words, picture_aspect
from ..section_types import Built, Section

#: The block a picture rest prints, and the block a quote rest prints: one each, in the style.
PLATE = "breather-plate"
QUOTE = "breather-quote"
#: The section's own name and id, for the plan's page.
SECTION = "breather"
#: The feature opener page the rest becomes when the run has no still and no quote.
OPENER = "opener"


def breather(
    style: Style,
    plan: EditorialPlan,
    facts: Mapping[str, ItemFacts],
    cuts: Mapping[str, Cut],
    *,
    width_px: int,
    type_scale: TypeScale | None = None,
    drawn: set[str] | None = None,
    page_px: tuple[int, int] | None = None,
    trim_px: tuple[int, int, int] | None = None,
) -> Section | None:
    """The one page of air this edition earned, or None when it earned none.

    `drawn` is the edition's registry of picture addresses already printed: the rest never
    shows a file twice. It is read, never written: the rest is built after every section it
    could dedupe, so a write here would only poison the composer's next trial build.
    """
    move = next((one for one in plan.art.moves if one.code == "breathing_page"), None)
    if move is None or not move.on:
        return None
    run = plan.text_run
    if run is None or len(run.ids) < 2:
        return None
    air = air_label(style, plan, move.params)
    item = rest_item(style, run, facts, width_px, cuts, air, type_scale, drawn, page_px, trim_px)
    if item is None:
        return None
    return Section(
        name=SECTION,
        section_id=SECTION,
        items=(item,),
        head=(),
        starts_page=True,
        air=True,
        stream=False,
    )


def air_label(style: Style, plan: EditorialPlan, params: Mapping[str, object]) -> str:
    """The one line over the rest, from the style's own words and the sections it names."""
    before = desk_name(plan, str(params.get("slot") or ""))
    if params.get("because") == "rows":
        after = desk_name(plan, str(params.get("after") or ""))
        if not after:
            # A half-labelled template is a cut-off phrase on the page. A rest
            # with only one named desk states that desk, not a broken sentence.
            return style.labels.get("air.run", "A rest in {section}").replace(
                "{section}", before or style.labels.get("air.section", "")
            )
        rows = style.labels.get("air.rows", "")
        return (
            rows.replace("{before}", before)
            .replace("{after}", after)
            .replace(" · one page of air", "")
        )
    return style.labels.get("air.run", "{section}").replace(
        "{section}",
        desk_name(plan, str(params.get("slot") or "")) or style.labels.get("air.section", ""),
    )


def desk_name(plan: EditorialPlan, key: str) -> str:
    """The printed name of the desk an item or a section belongs to, or ""."""
    for desk in plan.desks:
        if desk.desk_id == key or key in desk.item_ids:
            return desk.name
    return ""


def rest_item(
    style: Style,
    run: TextRun,
    facts: Mapping[str, ItemFacts],
    width_px: int,
    cuts: Mapping[str, Cut],
    air: str,
    type_scale: TypeScale | None,
    drawn: set[str] | None,
    page_px: tuple[int, int] | None = None,
    trim_px: tuple[int, int, int] | None = None,
) -> Item | None:
    """The rest's one block: the run's biggest unprinted still, else its own quote.

    `page_px` is the page's content measure and height. When it is stated, the plate runs the
    measure and stops where it would take more than `beat.rest_plate_share` of the height: the
    page negotiates with the still (a portrait narrows, a landscape spans), where it used to
    print every plate at one column's width and leave two-thirds of the page empty.
    """
    # Read only: the rest is built after every section it could dedupe, so a write to the
    # registry here can only poison the composer's next trial build (the 18 -> 19 fault).
    taken = set(drawn or ())
    plate = best_picture(run.ids, facts, taken)
    if plate is not None:
        item_id, item_facts = plate
        values = {**item_words(style, item_facts), "air": air}
        wide = plate_width(style, item_facts, width_px, page_px)
        item = block_item(
            style,
            PLATE,
            values,
            wide,
            cuts,
            item=item_facts,
            item_id=item_id,
            group_id=f"air:{item_id}",
            type_scale=type_scale,
        )
        # The plate sits on the page's own centre line: a rest is the one page that is
        # composed about its middle, not set flush to the column it used to take.
        if trim_px is not None and bleeds(style, item_facts, page_px, trim_px):
            return bled(style, item, item_facts, values, cuts, type_scale, trim_px, page_px)
        shift = ((page_px[0] if page_px else wide) - wide) // 2
        if shift > 0:
            item = replace(
                item, parts=tuple(replace(part, x_px=part.x_px + shift) for part in item.parts)
            )
        return item
    quoted = best_quote(run, facts)
    if quoted is None:
        return None
    item_id, item_facts, block = quoted
    values = {
        **item_words(style, item_facts),
        "air": air,
        "block.text": block.text,
        "block.by": block.by or item_facts.creator.name,
    }
    quoted_item = block_item(
        style,
        QUOTE,
        values,
        width_px,
        cuts,
        item=item_facts,
        item_id=item_id,
        group_id=f"air:{item_id}",
        block_index=item_facts.body.index(block),
        type_scale=type_scale,
    )
    # A sheet page sets its phrase about the middle too. The plate has always been composed
    # this way ("a rest is the one page that is composed about its middle"); the quote never
    # was, so 2 Dec's phrase sat at the head edge and left two thirds of its sheet empty
    # (0, 125 on an 1123 px sheet after the desk split took both dominating stills).
    if (
        page_px is not None
        and trim_px is not None
        and style.beat is not None
        and SECTION in style.beat.sheet_sections
    ):
        move = max(0, (page_px[1] - quoted_item.height_px) // 2)
        if move:
            quoted_item = replace(
                quoted_item,
                parts=tuple(replace(one, y_px=one.y_px + move) for one in quoted_item.parts),
            )
    return quoted_item


def bleeds(
    style: Style,
    item: ItemFacts,
    page_px: tuple[int, int] | None,
    trim_px: tuple[int, int, int] | None,
) -> bool:
    """Whether the still runs to the trim: it is wide enough that, edge to edge, it still stops
    inside `beat.rest_plate_bleed_share` of the page (the page negotiates; a portrait keeps
    its air)."""
    aspect = picture_aspect(item)
    if page_px is None or trim_px is None or style.beat is None or aspect <= 0:
        return False
    return trim_px[0] / aspect <= page_px[1] * style.beat.rest_plate_bleed_share


def bled(
    style: Style,
    item: Item,
    facts: ItemFacts,
    values: Slots,
    cuts: Mapping[str, Cut],
    type_scale: TypeScale | None,
    trim_px: tuple[int, int, int],
    page_px: tuple[int, int] | None = None,
) -> Item:
    """The plate drawn at the trim's width, its words kept at the measure.

    The block is built twice: once at the measure (the words) and once at the trim (the
    picture, so the rendition holds the wider box). The measured picture replaces the narrow
    one, starts at the page's left edge, and the parts under it move down by the height it
    gained. Only the picture breaks the margin; the type keeps the column the reader knows.
    """
    trim, _, top = trim_px
    wide = block_item(
        style,
        PLATE,
        values,
        trim,
        cuts,
        item=facts,
        item_id=item.item_id,
        group_id=item.group_id,
        type_scale=type_scale,
    )
    old = next((one for one in item.parts if one.type == "picture"), None)
    new = next((one for one in wide.parts if one.type == "picture"), None)
    if old is None or new is None:
        return item
    delta = new.height_px - old.height_px
    total = item.height_px + delta
    # A sheet page (`beat.sheet_sections`) prints no running head, so the plate owns the whole
    # sheet. A plate and its words that fill the sheet (`page_fill_min`) lift to the head edge;
    # one that leaves air hangs in the middle of the sheet, a band of picture with the paper
    # above and below it. The sides are claimed (`write.claim_bleed`); the lift is the block's,
    # because a picture keeps its own rectangle (`shot_fit`): a taller box would only letterbox it.
    edges: tuple[BleedEdge, ...] = ("left", "right")
    move = 0
    if SECTION in style.beat.sheet_sections and page_px is not None:  # type: ignore[union-attr]
        if total + top >= page_px[1] * style.beat.page_fill_min:  # type: ignore[union-attr]
            move = -(top + old.y_px)
            total += move
        else:
            move = max(0, (page_px[1] - total) // 2)
            total = page_px[1]
    parts = tuple(
        replace(new, x_px=0, y_px=old.y_px + move, bleed=edges)
        if one is old
        else replace(one, y_px=one.y_px + delta + move)
        if one.y_px > old.y_px
        else replace(one, y_px=one.y_px + move)
        for one in item.parts
    )
    return replace(item, parts=parts, height_px=total)


def plate_width(
    style: Style, item: ItemFacts, width_px: int, page_px: tuple[int, int] | None
) -> int:
    """The widest the still may draw: the measure, or less when its height would pass the share."""
    aspect = picture_aspect(item)
    if page_px is None or style.beat is None or aspect <= 0:
        return width_px
    measure, height = page_px
    return max(width_px, min(measure, int(height * style.beat.rest_plate_share * aspect)))


def best_picture(
    candidates: Sequence[str], facts: Mapping[str, ItemFacts], drawn: set[str]
) -> tuple[str, ItemFacts] | None:
    """The biggest still of the run that the paper has not printed yet, or None.

    Biggest by its measured pixels, so the page shows the photograph that can hold it, and
    only a picture that can dominate a page is offered at all (`can_dominate`). The item id
    breaks a tie, so the same run of material chooses the same still twice.
    """
    best: tuple[tuple[int, float, str], str, ItemFacts] | None = None
    for item_id in candidates:
        item = facts.get(item_id)
        picture = item.picture if item is not None else None
        if (
            item is None
            or picture is None
            or not picture.url
            or of(picture).affordance.refusal == "missing_file"
        ):
            continue
        if src_key(picture.url) in drawn:
            continue
        if not can_dominate(picture):
            # A still that cannot hold a page is not a page of air: it is a strip with a
            # hole under it, which Judge1 counted as an empty band (routing #5).
            continue
        rank = (
            (of(picture).capacity.px_w or 0) * (of(picture).capacity.px_h or 0),
            picture_aspect(item),
            item_id,
        )
        if best is None or rank > best[0]:
            best = (rank, item_id, item)
    return (best[1], best[2]) if best is not None else None


def best_quote(
    run: TextRun, facts: Mapping[str, ItemFacts]
) -> tuple[str, ItemFacts, BodyBlock] | None:
    """The run's first quote block the page can set whole, or None.

    The window is the one the quote spread already states (§2d): three lines is a phrase, six
    is body text at display size. Reading order decides, so the rest is deterministic.
    """
    for item_id in run.ids:
        item = facts.get(item_id)
        if item is None:
            continue
        for block in item.body:
            if block.kind != "quote":
                continue
            words = block.words if block.words is not None else len(block.text.split())
            if QUOTE_MIN_WORDS <= words <= QUOTE_MAX_WORDS:
                return (item_id, item, block)
    return None


def prints(section: Section) -> set[str]:
    """Every item id a section prints: its features, its items and the pairs they name."""
    ids = set(section.features)
    for item in section.items:
        item_id = getattr(item, "item_id", None)
        if item_id:
            ids.add(str(item_id))
        group = getattr(item, "group_id", None) or ""
        if group:
            ids.add(group)
    return ids


def slot_index(sections: Sequence[Section], slot: str) -> int | None:
    """Where the record's slot prints: the section's own id, name, desk or a printed item."""
    found = None
    for at, section in enumerate(sections):
        if slot and (section.section_id == slot or section.name == slot or section.desk_id == slot):
            found = at
            continue
        if slot and slot in prints(section):
            found = at
    return found


def printed_files(sections: Sequence[Section], facts: Mapping[str, ItemFacts]) -> set[str]:
    """Every picture address the edition's sections already print, by their items.

    The rest may not show a file twice (the owner's review of the breathing page, 23 Nov).
    The sections are built before the rest, so this set is the honest answer to "is it
    unprinted", and reading it never changes a page.
    """
    used: set[str] = set()
    for section in sections:
        for item_id in prints(section):
            item = facts.get(item_id)
            picture = item.picture if item is not None else None
            key = src_key(picture.url) if picture is not None else ""
            if key:
                used.add(key)
    return used


def with_rest(sections: Sequence[Section], rest: Section | None, slot: str) -> list[Section]:
    """The edition's sections with the rest placed after the wall it answers.

    `slot` is the item or section the record names. The rest is never the first section and
    never the last: the opening is the paper's and More closes it (amendment 11 §2c). When the
    slot names no section the rest is dropped rather than guessed at, and the day prints its
    paper without air. The section after the rest opens its own page: the rest is the whole of
    its page, and a head that prints under it would make it a page of text.
    """
    if rest is None or len(sections) < 3:
        return list(sections)
    index = slot_index(sections, slot)
    if index is None or index >= len(sections) - 1:
        return list(sections)
    after = replace(sections[index + 1], starts_page=True)
    # The rest is the paper's page of air, but it still belongs to the desk whose section it
    # follows, so the desk order and the desk-owned page checks read one desk per section.
    rest = replace(rest, desk_id=sections[index].desk_id)
    return [*sections[: index + 1], rest, after, *sections[index + 2 :]]


def opener_page(section: Section) -> Section | None:
    """The next article's own head on a page of its own (owner decision 17).

    The whole head MOVES here: the article keeps its body and prints no head again, so every
    word on the page is the article's own and prints once. The block is the one the article
    already built (`article-head`, or a story's plate head), never a second vocabulary.
    """
    if not section.head or not section.features:
        return None
    return Section(
        name=OPENER,
        section_id=OPENER,
        items=(),
        head=tuple(section.head),
        # The feature keeps its claim: the running head names its section and the length of
        # the article the page opens, exactly as a body page of that article would.
        features=tuple(section.features),
        starts_page=True,
        air=True,
        stream=False,
        desk_id=section.desk_id,
    )


def _page_px(state: Built) -> tuple[int, int] | None:
    """The frame's content measure and height, or None when the frame is not in the style."""
    frame = next((one for one in state.style.frames if one.frame_id == state.frame_id), None)
    if frame is None:
        return None
    return frame.content_px, frame.height_px - frame.margin_top_px - frame.margin_bottom_px


def _trim_px(state: Built) -> tuple[int, int, int] | None:
    """The frame's trim width, left and top margins: where a bleed starts and how far it runs."""
    frame = next((one for one in state.style.frames if one.frame_id == state.frame_id), None)
    return None if frame is None else (frame.width_px, frame.margin_left_px, frame.margin_top_px)


def arc(state: Built) -> list[Section]:
    """The edition's sections with its one earned page of air, when it earned one (§2c).

    The editor states the wall, its slot and the form the facts allow. The still/quote rest
    sits after the section the slot names, as the mockup's C page does. When the run has
    neither, the next article of the run OPENS a page of its own (decision 17): its own head
    moves there and its body follows, so the reader meets the next feature the way a magazine
    opens one. A day that earned no rest gets its sections back unchanged.
    """
    sections = list(state.sections)
    move = next((one for one in state.plan.art.moves if one.code == "breathing_page"), None)
    slot = str((move.params if move is not None else {}).get("slot") or "")
    rest = breather(
        state.style,
        state.plan,
        state.facts,
        state.cuts,
        width_px=state.column_width,
        type_scale=state.type_scale,
        drawn=printed_files(sections, state.facts) | set(state.drawn),
        page_px=_page_px(state),
        trim_px=_trim_px(state),
    )
    if rest is not None:
        return with_rest(sections, rest, slot)
    run = state.plan.text_run
    if run is None or len(run.ids) < 2:
        return sections
    index = slot_index(sections, run.ids[1])
    if index is None or index == 0:
        return sections
    rest = opener_page(sections[index])
    if rest is None:
        return sections
    opened = replace(sections[index], head=(), starts_page=True)
    return [*sections[:index], rest, opened, *sections[index + 1 :]]
