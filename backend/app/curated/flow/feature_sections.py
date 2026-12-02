"""The feature section procedure: lead, article, stream and their helpers.

`flow.js`'s `buildSections` is the reference. A section is an optional head and a stream of
column items. Heads stay whole except an oversized lead, which continues at measured lines.
The lead goes first, then each feature prints as an article, a notice, an album or a piece of
the mixed stream, chosen by the style's own section rules (`Style.section_for`), never by a
constant here. Notices are arranged before they are placed (§7.4), notes are numbered through
the edition in page order, and a paired item prints as one line after the feature it belongs to.

The numbers this file uses — the space between two items, the shape of a notice run — come
from the style's spacing and `notices` rules. It chooses no size.
"""

from __future__ import annotations

from collections.abc import Sequence
from dataclasses import replace

from app.curated.contracts.body_cut import BodyCut
from app.curated.contracts.editorial import EditorialPlan, Feature, LedgerNumber, PullQuote
from app.curated.contracts.facts import ItemFacts
from app.curated.contracts.page_plan import EndMark
from app.curated.contracts.picture_facts import of
from app.curated.contracts.style import Style

from .block_layout import height_of, render
from .blocks import BlockContext, is_video
from .columns import Item
from .cut_trace import identity as cut_identity
from .desk_words import head_name, lede
from .errors import FlowError
from .exhibit import FRAMES, story_exhibit, story_head
from .keyed import Keyed
from .leadhead import Note, head_parts, lead_head, note_item
from .openers import (
    main_ending,
    main_opener,
    opener_reason,
    opener_span_px,
)
from .pairing import pairing_items
from .pieces import (
    _image_item,
    block_item,
    box_of,
    column_rule,
    gap,
    item_words,
    length_label,
    printed_length,
    reader_view_words,
    src_key,
)
from .printed import PrintedIds
from .printed_body import feature_body
from .printed_body import label as cut_label
from .returned import hand_back, return_also, return_pairing
from .row import preview_grid
from .section_types import (
    SECTION_ARTICLE,
    SECTION_LEAD,
    Built,
    make_section,
    record_drawn,
)

#: The width of the rundown's one block: `magazine.html`'s `.groups{max-width:520px}`, which is
#: where its 58 px row is measured (a title stands on one line there; at a 306 px column it
#: wraps and the row grows). A narrower frame pours the block at its own width (§5, §8.0).
RUNDOWN_BLOCK_PX = 520


def _ordered(plan: EditorialPlan) -> list[Feature]:
    """The lead first, then the features in the plan's order.

    Only an edition reaches this: a rundown edition names no lead (§8.0).
    """
    if plan.lead is None:
        raise FlowError("the plan names no lead, so it is not an edition the builder orders")
    features = {feature.item_id: feature for feature in plan.features}
    lead = features[plan.lead]
    return [lead, *(f for f in plan.features if f.item_id != lead.item_id)]


def _column_figure(state: Built, item: ItemFacts) -> list[Item]:
    """The lead's picture as the first item of its stream, at the column's own width.

    A demoted picture (no opener row earned it) is not a half-width block with air beside it:
    it opens column one and the prose runs under it, exactly as a body image prints
    (owner's note, 30 Nov 2026). Its file is recorded, so the body never draws it twice.
    """
    from app.curated.contracts.facts import BodyBlock

    picture = item.picture
    if picture is None or of(picture).affordance.refusal is not None:
        # A picture the facts refused (a missing file) draws nothing: no figure, no gap.
        return []
    block = BodyBlock(kind="image", picture=picture, text="")
    try:
        figure = _image_item(
            state.style,
            block,
            0,
            item,
            state.cuts,
            state.column_width,
            state.type_scale,
        )
    except (FlowError, IndexError):
        # A block that renders no picture prints no figure rather than refusing the paper.
        return []
    if not any(part.type == "picture" for part in figure.parts):
        return []
    return [figure, gap(state.style.tokens.spacing_px[0])]


def _plate_refused(state: Built, feature: Feature, item: ItemFacts) -> bool:
    """Whether the opener rows refused this lead's art, so no plate may print it large."""
    opener = main_opener(state.style, feature, item, used=state.openers_used)
    return opener is not None and opener.opener_id == "type"


def _lead_head_name(state: Built, feature: Feature, item: ItemFacts, fallback: str | None) -> str:
    """The head block a lead prints in: the opener row's, when its head leaves room to read.

    A picture-led head is the tallest thing a page can print; if it would leave the body less
    than the row allows, the row is refused (with a reason) and the section's own block prints.
    """
    opener = main_opener(state.style, feature, item, used=state.openers_used)
    if opener is None or not opener.head_block:
        return fallback or ""
    frame = next((one for one in state.style.frames if one.frame_id == state.frame_id), None)
    if frame is None:
        return opener.head_block
    room = frame.height_px - frame.margin_top_px - frame.margin_bottom_px
    if opener.head_share <= 0:
        return opener.head_block
    trial, _ = lead_head(
        state.style,
        state.cuts,
        item,
        (),
        block_name=opener.head_block,
        values=_values(state, item),
        width_px=state.frame_width,
        gutter_px=state.gutter_px,
        scale=state.scale,
        opener_picture=state.lead_picture,
        picture_stated=state.lead_picture_stated,
        type_scale=state.type_scale,
        picture_span_px=opener_span_px(state, item),
    )
    if height_of(trial) > room * opener.head_share:
        state.opener_refused[item.item_id] = "room"
        return fallback or ""
    return opener.head_block


def _lead(state: Built, feature: Feature, item: ItemFacts, notes: Sequence[Note]) -> None:
    """The lead: its head across the columns, then its body poured after it.

    The head prints the lead's picture with its notes beside it (page kit §5, "beside the
    picture"): `flow.js`'s `.lead-row` puts the rail in what the picture leaves, 34 px away.
    A lead whose picture leaves no room for a rail (the phone frame) keeps its notes in the
    stream, under the picture, which is where they printed before the rail existed.

    A lead the style gives a head block of its own kind — a video's `watch` head — prints on the
    cover alone (§8.0, the owner's decision of 16 November): the cover is its page, so the body
    prints no watch page for it. What is left of such a lead is not the video — its reasons'
    notes and its pairing line — and it opens the body, so the next section follows it there.
    """
    style = state.style
    main_ending(state, feature, item)
    section = lede(style, SECTION_LEAD)
    name = head_name(style, section, item)
    if name != section.head_block:
        held = set(state.paired)
        leftovers = _stream_of(state, feature, item, notes, card=None, notes_first=True, body=False)
        # The lead's pairing prints on the cover or in the rundown, never on this page (§8.0, the
        # owner's decision of 16 November): the cover holds its items, or they are rundown rows.
        items = [one for one in leftovers if not (one.group_id or "").startswith("pairing")]
        if not state.pairing_on_cover:
            state.paired = held
            state.returned = hand_back(state, feature)
        state.sections.append(
            make_section(
                state,
                name=SECTION_LEAD,
                section_id=SECTION_LEAD,
                items=tuple(items),
                stream=section.stream,
            )
        )
        return
    pull = feature.pull
    exhibit = story_exhibit(item, _lead_drawn(state, item), frames=1 if feature.paced else FRAMES)
    if exhibit is not None and _plate_refused(state, feature, item):
        # No opener row earned this item's art (a soft or small picture), so the plate would
        # print the same file at the measure the rows just refused: the lead keeps its words
        # and the head's own small slot, and the plan says `plate` (D1, ruling 6).
        state.opener_refused[item.item_id] = "plate"
        exhibit = None
    if exhibit is not None:
        # A story with three undrawn pictures prints one plate under its words: the body
        # never stacks the same files down the column (§15 rule 3, the exhibit).
        head = story_head(
            state.style,
            state.cuts,
            item,
            exhibit,
            block_name=name,
            width_px=state.frame_width,
            gutter_px=state.gutter_px,
            scale=state.scale,
            type_scale=state.type_scale,
            mode="lead",
            notes=notes,
            ledger=state.plan.ledger,
            cut=feature.cut,
            end_block=state.cut_ends.get(item.item_id) if feature.cut is not None else None,
        )
        record_drawn(state, head)
        items = _stream_of(
            state,
            feature,
            item,
            notes,
            card=None,
            tail="cut-tail",
            notes_first=True,
            pull=pull,
        )
        state.sections.append(
            make_section(
                state,
                name=SECTION_LEAD,
                section_id=SECTION_LEAD,
                items=tuple(items),
                head=tuple(head),
                features=(item.item_id,),
                label=str(length_label(state.style, item, state.plan.ledger)),
                starts_page=section.starts_page,
                stock=section.starts_page,
                stream=section.stream,
                head_below_px=state.style.tokens.spacing_px[2],
                finding=opener_reason(state, feature, item) or exhibit.reason(),
            )
        )
        return
    demoted = _plate_refused(state, feature, item) and item.picture is not None
    head, railed = lead_head(
        style,
        state.cuts,
        item,
        notes,
        block_name=_lead_head_name(state, feature, item, name),
        values=_values(state, item),
        width_px=state.frame_width,
        gutter_px=state.gutter_px,
        scale=state.scale,
        # A demoted picture is a column figure, never a half-width block with air beside it:
        # the head prints no picture and the stream opens with the picture at column width.
        opener_picture=None if demoted else state.lead_picture,
        picture_stated=True if demoted else state.lead_picture_stated,
        picture_span_px=None if demoted else opener_span_px(state, item),
    )
    # The lead's head prints its picture: note it before the body is built, so the body does
    # not print the same file again (the owner's finding, 17 November: the opener's still was
    # repeated on the page after it).
    record_drawn(state, head)
    # The lead's head already prints its picture and its words, so its stream has no card.
    # A demoted picture opens the stream instead, at the column's own width.
    items = [
        *(_column_figure(state, item) if demoted else ()),
        *_stream_of(
            state,
            feature,
            item,
            () if railed else notes,
            card=None,
            tail="cut-tail",
            notes_first=not railed,
            pull=pull,
            pairing=False,
        ),
    ]

    state.sections.append(
        make_section(
            state,
            name=SECTION_LEAD,
            section_id=SECTION_LEAD,
            items=tuple(items),
            head=tuple(head),
            features=(item.item_id,),
            label=str(length_label(style, item, state.plan.ledger)),
            starts_page=section.starts_page,
            stock=section.starts_page,
            stream=section.stream,
            head_below_px=style.tokens.spacing_px[2],
            finding=opener_reason(state, feature, item),
        )
    )


def _lead_drawn(state: Built, item: ItemFacts) -> set[str]:
    """The registry the lead's plate reads: what is drawn, plus the cover's reserved still.

    The lead's own picture belongs to the cover (the opener takes the item's second picture,
    the owner's decision of 16 November), so the exhibit never takes it even when the cover
    prints no file: the story's plate is made of the pictures a reader has not seen.
    """
    drawn = set(state.drawn)
    if item.picture is not None:
        drawn.add(src_key(item.picture.url))
    return drawn


def _article(state: Built, feature: Feature, item: ItemFacts, notes: Sequence[Note]) -> None:
    """A full article long enough to take a spanning head (page kit §7.2)."""
    style = state.style
    main_ending(state, feature, item)
    section = lede(style, SECTION_ARTICLE)
    pull = feature.pull
    exhibit = story_exhibit(item, state.drawn, frames=1 if feature.paced else FRAMES)
    if exhibit is not None:
        head = story_head(
            style,
            state.cuts,
            item,
            exhibit,
            block_name=head_name(style, section, item),
            width_px=state.frame_width,
            gutter_px=state.gutter_px,
            scale=state.scale,
            type_scale=state.type_scale,
            mode="article",
            feature=feature,
            ledger=state.plan.ledger,
            picture_span_px=opener_span_px(state, item),
            cut=feature.cut,
            end_block=state.cut_ends.get(item.item_id) if feature.cut is not None else None,
        )
    else:
        head = head_parts(
            state.style,
            state.cuts,
            head_name(state.style, section, item),
            item,
            width_px=state.frame_width,
            feature=feature,
            scale=state.scale,
            values=_values(state, item),
        )
    record_drawn(state, head)
    items = _stream_of(
        state, feature, item, notes, card=section.card_block, pull=pull, pairing=False
    )
    state.sections.append(
        make_section(
            state,
            name=SECTION_ARTICLE,
            section_id=SECTION_ARTICLE,
            items=tuple(items),
            head=tuple(head),
            features=(item.item_id,),
            label=str(length_label(style, item, state.plan.ledger)),
            stream=section.stream,
            head_below_px=style.tokens.spacing_px[2],
            finding=opener_reason(state, feature, item)
            or (exhibit.reason() if exhibit is not None else None),
        )
    )


def _end_mark(style: Style, cut: BodyCut | None, end_block: int | None) -> EndMark | None:
    """The story's end mark, when the paper cut it short and the shape states a look.

    The look is style data (`pages.shapes.<length>.end_mark`): the size comes from the face's cap
    height so a reader's cut change never resizes the box, the ink is the shape's tone, and the air
    after the last word is the shape's gap (owner, D138/D162).
    """
    if cut is None or end_block is None or cut.end_block is None or end_block >= cut.end_block:
        return None
    # The look is the style's own row: its size is stated beside the cap height it is drawn
    # from, so a shape that wants a heavier or lighter tombstone changes one number.
    return style.pages.shape(style.pages.default_shape).end_mark


def _stream_of(
    state: Built,
    feature: Feature,
    item: ItemFacts,
    notes: Sequence[Note],
    *,
    card: str | None,
    tail: str | None = None,
    notes_first: bool = False,
    body: bool = True,
    pull: PullQuote | None = None,
    pairing: bool = False,
) -> list[Item]:
    """A feature's own stream: its card, its body (full or preview), its notes, its pairing.

    The card is what `flow.js` calls `card`: the picture and the words a spanning head
    would print. A section whose head prints them already names no card (page kit §7.2).

    `body=False` is a lead whose page is the cover (§8.0): only what is left of it prints, so
    the video's words are not set a second time. `tail` is the line a preview adds, and a video
    prints none: the length over its still already names the time (plan §8.0).

    `pairing=False` is a main: the pairing block is another item's words, and a main's page
    takes none (curated-edition-design §13). Its items return to the rundown instead, where
    they print as rows, so the block is not lost and never shares the piece's page.
    """
    style = state.style
    items: list[Item] = []
    # A preview's tail states the minutes (`preview-tail`): the card above must not repeat
    # them (§15 rules 7 and 11; DK0411's two "52 min read" lines).
    # A tail with no whole minute to hold back prints no line at all: no dash, no
    # estimate and no empty block for the critic to find (amendment 12, condition 4).
    cut = feature.cut
    printed_number, total_number = _cut_numbers(state, feature, cut)
    tailed = (
        tail is not None
        and cut is not None
        and cut.kind == "at_break"
        and bool(cut.label_key)
        and printed_number is not None
        and total_number is not None
        and total_number.value - printed_number.value >= 1
        and not is_video(item)
    )
    tail_words = (
        cut_label(state.style, cut.label_key, printed_number, total_number)
        if tailed and cut is not None and printed_number is not None and total_number is not None
        else None
    )
    if card is not None:
        items.extend(_card_of(state, item, card, length=not tailed))
    if body and item.body:
        # Owner decision 23 (Q1): the article's own quote block in the window IS the
        # pull-quote where it stands, so flow inserts no second copy of it. `pull.in_place`
        # carries that; a repeat is only an excerpt of a longer quotation or of the prose.
        repeats = pull is not None and not pull.in_place
        opener = main_opener(style, feature, item)
        end_block = (
            min(cut.end_block, state.cut_ends.get(feature.item_id, cut.end_block))
            if cut is not None and cut.end_block is not None
            else None
        )
        items.extend(
            feature_body(
                state.style,
                item,
                state.cuts,
                state.column_width,
                state.type_scale,
                state.scale,
                state.drawn,
                pull=pull if repeats else None,
                end_block=end_block,
                drop_cap=bool(opener and opener.drop_cap),
                start_block=cut.start_block if cut is not None else 0,
            )
        )
        if tailed:
            # The tail closes this item and never opens a column on its own: the item before it
            # takes the gap and the tail into its keep (§7.3, page kit's keep_with).
            last = len(items) - 1
            while last >= 0 and items[last].kind == "gap":
                last -= 1
            if last >= 0:
                items[last] = replace(items[last], keep_with=(last - last) + 2)
            items.append(gap(12))
            items.append(
                block_item(
                    style,
                    tail,
                    {**_values(state, item), "item.cut_tail": tail_words or Keyed("")},
                    state.column_width,
                    state.cuts,
                    type_scale=state.type_scale,
                    item=item,
                    item_id=item.item_id,
                    group_id="tail",
                    numbers=tail_words.numbers if tail_words else (),
                )
            )
        mark = _end_mark(state.style, cut, end_block)
        if mark is not None:
            # The story is cut, so it closes on its own mark: one printer's tombstone of ink
            # drawn after the last word the paper prints (owner, D138/D162). It rides the last
            # paragraph's own item, so the pour can never take the words and leave the mark, and
            # it is a box, never a glyph: no face is asked for a character it does not ship.
            last = next(
                (
                    index
                    for index in range(len(items) - 1, -1, -1)
                    if items[index].kind == "text"
                ),
                None,
            )
            if last is not None:
                items[last] = replace(items[last], end_mark=mark)
    note_items = _note_items(state, notes)
    if notes_first:
        items = [*[part for note in note_items for part in (gap(12), note)], *items]
    else:
        items = _with_notes(items, note_items)
    # A reading page carries only its own article (owner D59, am.29 §13): its paired items
    # and its ALSO members are another story's words, so this shape does not ask for them.
    # They fall to the printed-id authority: `printed_ids` -> `collect_more` puts the ones no
    # page printed in More. The plan states why (`pairing.returned`, `also.returned`).
    items.extend(_preview_items(state, feature))
    if pairing:
        items.extend(_pairing_items(state, feature))
    else:
        return_pairing(state, feature)
    return_also(state, feature)
    return items


def _preview_items(state: Built, feature: Feature) -> list[Item]:
    """One uniform grid after the edition's first early end, from style data."""
    cut = feature.cut
    if cut is None or cut.kind != "at_break":
        return []
    first = next(
        (
            one.item_id
            for one in state.plan.features
            if one.cut is not None and one.cut.kind == "at_break"
        ),
        None,
    )
    if first != feature.item_id:
        return []
    grid = state.style.body_cut.preview
    if state.frame_id not in grid.frames:
        return []
    order = list(state.plan.order)
    position = order.index(feature.item_id) if feature.item_id in order else -1
    # The paper-wide authority says which stories already have a home. A cut's
    # preview is filler only for stories nothing else will print.
    printed = PrintedIds.of_sections(state.sections, state.plan)
    ids = [
        identifier
        for identifier in order[position + 1 :]
        if identifier in state.facts
        and identifier != feature.item_id
        and not printed.includes(identifier)
    ][: grid.columns * grid.rows]
    if not ids:
        return []
    return [
        gap(12),
        preview_grid(
            state.style,
            state.cuts,
            state.facts,
            ids,
            [state.column_width],
            grid=grid,
            principal=feature.item_id,
            type_scale=state.type_scale,
        ),
    ]


def _cut_numbers(
    state: Built, feature: Feature, cut: BodyCut | None
) -> tuple[LedgerNumber | None, LedgerNumber | None]:
    """The two frame-keyed figures an edited cut's label prints."""
    if cut is None or getattr(cut, "kind", None) != "at_break":
        return None, None
    plan = state.plan
    if not plan.ledger.numbers:
        return None, None
    facts = state.facts.get(feature.item_id)
    if facts is None:
        return None, None
    key = cut_identity(
        plan, state.facts, state.style.body_cut, feature.item_id, cut, state.frame_id
    )
    prefix = f"item.{feature.item_id}.cut.{key}."
    return (
        plan.ledger.numbers.get(prefix + "printed"),
        plan.ledger.numbers.get(prefix + "total"),
    )


def _card_of(state: Built, item: ItemFacts, block_name: str, *, length: bool = True) -> list[Item]:
    """The block that opens a feature's stream, and the 12 px under it (flow.js `card`).

    A block whose parts all print nothing (an article with no picture names a card that is
    only a picture) opens nothing: the stream starts at its body. `length=False` leaves the
    minutes to the preview's own closing line, so one item states its length once.
    """
    style = state.style
    values = _values(state, item)
    if not length:
        values = {**values, "item.length": ""}
    parts = render(
        style,
        block_name,
        BlockContext(
            values=values,
            item=item,
            scale=state.scale,
            type_scale=state.type_scale,
        ),
        state.column_width,
        state.cuts,
    )
    # A card whose picture is already on a page prints its words alone (the owner's rule, 17
    # November): the card of the second item to carry one file is not a second picture.
    parts = [
        part for part in parts if part.type != "picture" or src_key(part.src) not in state.drawn
    ]
    if not parts:
        return []
    record_drawn(state, parts)
    keep = column_rule(style, "title_block").keep_with
    # No item id on the card: the browser's card is the feature's words, not a block or a
    # row, and the page names the feature it prints in `feats` (contract, `Page.feats`).
    return [box_of(parts, keep_with=keep, group_id="card"), gap(12)]


def _with_notes(items: list[Item], notes: Sequence[Item]) -> list[Item]:
    """A feature's notes follow its last lines and stay in their column (`withNotes`).

    The last non-gap item takes the notes into its keep, and the `tie` that lets them open
    the second column of a page but never a page of their own (page kit §7.3).
    """
    if not notes:
        return items
    last = len(items) - 1
    while last >= 0 and items[last].kind == "gap":
        last -= 1
    if last >= 0:
        tied = last - 1 if items[last].kind == "line" and items[last].first_line > 0 else last
        items[tied] = replace(items[tied], keep_with=(last - tied) + len(notes), tie=True)
    for note in notes:
        items.append(gap(12))
        items.append(note)
    return items


def _values(state: Built, item: ItemFacts) -> dict[str, str | Keyed]:
    """The slots a block may name about this item (page kit §5, "Needs").

    A reading item's length is what the settled ledger charges for the words this
    edition prints, not the source's full length. The source's own length stays a
    separate key and is not silently rewritten (ADR amendment 10 §1).
    """
    values = item_words(state.style, item)
    aggregators = {
        one.strip() for one in state.style.labels.get("credit.aggregator_sources", "").split(",")
    }
    if item.source_id in aggregators:
        values["item.creator"] = ""
    # One printed-minutes figure: the cut the frame prints, not the source's length. The
    # head, the tail, the desk line and the ledger all read this prefix (owner, 30 Nov).
    feature = next((one for one in state.plan.features if one.item_id == item.item_id), None)
    cut = feature.cut if feature is not None else None
    values["item.length"] = printed_length(
        state.style,
        state.plan,
        item,
        cut=cut,
        end_block=state.cut_ends.get(item.item_id) if cut is not None else None,
    )
    values["item.more"] = reader_view_words(item, state.plan.ledger)
    return values


def _note_items(state: Built, notes: Sequence[Note]) -> list[Item]:
    """The margin notes that follow a feature, one item each (§5 margin note)."""
    return [note_item(state.style, state.cuts, state.column_width, note) for note in notes]


def _pairing_items(state: Built, feature: Feature) -> list[Item]:
    """The pairing line that follows a feature, from the builder's own state (§5 pairing)."""
    return pairing_items(
        feature,
        style=state.style,
        cuts=state.cuts,
        pairings=state.plan.pairings,
        facts=state.facts,
        paired=state.paired,
        column_width=state.column_width,
        type_scale=state.type_scale,
        ledger=state.plan.ledger,
    )


def _label(style: Style, key: str, default: str) -> str:
    """A word from the style's label table, or the default when the style has none."""
    return style.labels.get(key, default)
