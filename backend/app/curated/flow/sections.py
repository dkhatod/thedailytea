"""The edition as sections, in reading order: page kit §7.2's list before the pour.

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

from collections.abc import Callable, Mapping, Sequence
from dataclasses import replace

from app.curated.contracts.body_cut import BodyCut
from app.curated.contracts.editorial import EditorialPlan, Feature, LedgerNumber, PullQuote
from app.curated.contracts.facts import ItemFacts, Picture
from app.curated.contracts.style import Style, TypeScale
from app.curated.typeset import Cut

from .block_layout import render
from .blocks import BlockContext, Part, is_video
from .columns import Item
from .cut_trace import identity as cut_identity
from .desk_words import head_name, lede
from .errors import FlowError
from .exhibit import FRAMES, story_exhibit, story_head
from .furniture.breather import arc
from .furniture.story_also import also_items
from .keyed import Keyed
from .leadhead import Note, head_parts, lead_head, note_item
from .notices import Notices, NoticeSection
from .pairing import pairing_items
from .pieces import (
    block_item,
    box_of,
    column_rule,
    gap,
    item_words,
    length_label,
    printed_length,
    reader_view_words,
    short_entry_block,
    src_key,
)
from .printed_body import feature_body
from .printed_body import label as cut_label
from .returned import with_returned
from .row import preview_grid
from .section_exhibits import stage_exhibits
from .section_types import (
    SECTION_ARTICLE,
    SECTION_LEAD,
    SECTION_MIXED,
    SECTION_RUNDOWN,
    Built,
    Section,
    SectionGroup,
    make_section,
    record_drawn,
)

#: The width of the rundown's one block: `magazine.html`'s `.groups{max-width:520px}`, which is
#: where its 58 px row is measured (a title stands on one line there; at a 306 px column it
#: wraps and the row grows). A narrower frame pours the block at its own width (§5, §8.0).
RUNDOWN_BLOCK_PX = 520


def lead_on_cover(style: Style, plan: EditorialPlan, facts: Mapping[str, ItemFacts]) -> bool:
    """Whether the lead prints on the cover alone: the style gives its kind a head of its own."""
    item = facts.get(plan.lead) if plan.lead is not None else None
    if item is None:
        return False
    section = lede(style, SECTION_LEAD)
    return head_name(style, section, item) != section.head_block


def build(
    style: Style,
    plan: EditorialPlan,
    facts: Mapping[str, ItemFacts],
    cuts: Mapping[str, Cut],
    *,
    frame_id: str = "a4",
    frame_width: int = 0,
    column_width: int = 0,
    gutter_px: int = 0,
    column_widths: Sequence[int] = (),
    scale: float = 0.0,
    lead_picture: Picture | None = None,
    lead_picture_stated: bool = False,
    type_scale: TypeScale | None = None,
    pairing_on_cover: bool = False,
    arrangements: Mapping[str, str] | None = None,
    templates: Mapping[str, str] | None = None,
    crowns: Mapping[int, str] | None = None,
    drawn: set[str] | None = None,
    cut_ends: Mapping[str, int] | None = None,
) -> list[Section]:
    """The edition's sections, in the reading order the editorial plan gives.

    `drawn` is the registry of picture addresses the edition claims before it builds: the cover
    is page one, so the still it prints is claimed first and the body defers to it (§15 rule 8).
    """
    state = Built(
        style=style,
        plan=plan,
        facts=facts,
        cuts=cuts,
        frame_id=frame_id,
        frame_width=frame_width,
        column_width=column_width,
        gutter_px=gutter_px,
        column_widths=tuple(column_widths),
        scale=scale,
        lead_picture=lead_picture,
        lead_picture_stated=lead_picture_stated,
        type_scale=type_scale or TypeScale(),
        pairing_on_cover=pairing_on_cover,
        arrangements=dict(arrangements or {}),
        templates=dict(templates or {}),
        crowns=dict(crowns or {}),
        drawn=set(drawn or ()),
        cut_ends=dict(cut_ends or {}),
    )
    state.notices = Notices(
        style=style,
        cuts=cuts,
        frame_width=frame_width,
        column_width=column_width,
        gutter_px=gutter_px,
        scale=scale,
        pairing=lambda feature: _pairing_items(state, feature),
        ledger=state.plan.ledger,
        drawn=state.drawn,
    )
    from .deskflow import build_desks, print_features

    if plan.desks:
        # The paper prints desks: each one in the plan's order, in its own format (§8.0).
        build_desks(state)
        # A desk that holds a suite of three pictured items stages them as one exhibit, then
        # its own pages print the rest. The post-pass is here because the desk's material is
        # only known after it is built, and the plate is a section head, not a desk rule.
        stage_exhibits(state)
        # A section with no story, no filler and no item-bearing head can only print
        # a desk label and a rule. On a short desk that label landed on the previous
        # department's page (Watching inside News on heavy-14); it is a contents line.
        state.sections[:] = [
            section
            for section in state.sections
            if section.items
            or section.pages is not None
            or any(part.item_id for part in section.head)
        ]
        return arc(state)
    if plan.kind == "rundown":
        # A rundown edition prints no lead and no feature: cover, then the day's rows (§8.0).
        _rundown(state)
        return arc(state)
    print_features(state, _ordered(plan))
    _flush_notices(state)
    _rundown(state)
    return arc(state)


def _ordered(plan: EditorialPlan) -> list[Feature]:
    """The lead first, then the features in the plan's order.

    Only an edition reaches this: a rundown edition names no lead (§8.0).
    """
    if plan.lead is None:
        raise FlowError("the plan names no lead, so it is not an edition the builder orders")
    features = {feature.item_id: feature for feature in plan.features}
    lead = features[plan.lead]
    return [lead, *(f for f in plan.features if f.item_id != lead.item_id)]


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
            state.returned = [
                item_id
                for pairing in state.plan.pairings
                if pairing.feature_id == feature.item_id
                for item_id in pairing.item_ids
                if item_id in state.facts
            ]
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
                finding=exhibit.reason(),
            )
        )
        return
    head, railed = lead_head(
        style,
        state.cuts,
        item,
        notes,
        block_name=name,
        values=_values(state, item),
        width_px=state.frame_width,
        gutter_px=state.gutter_px,
        scale=state.scale,
        opener_picture=state.lead_picture,
        picture_stated=state.lead_picture_stated,
    )
    # The lead's head prints its picture: note it before the body is built, so the body does
    # not print the same file again (the owner's finding, 17 November: the opener's still was
    # repeated on the page after it).
    record_drawn(state, head)
    # The lead's head already prints its picture and its words, so its stream has no card.
    items = _stream_of(
        state,
        feature,
        item,
        () if railed else notes,
        card=None,
        tail="cut-tail",
        notes_first=not railed,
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
            label=str(length_label(style, item, state.plan.ledger)),
            starts_page=section.starts_page,
            stock=section.starts_page,
            stream=section.stream,
            head_below_px=style.tokens.spacing_px[2],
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
    items = _stream_of(state, feature, item, notes, card=section.card_block, pull=pull)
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
            finding=exhibit.reason() if exhibit is not None else None,
        )
    )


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
) -> list[Item]:
    """A feature's own stream: its card, its body (full or preview), its notes, its pairing.

    The card is what `flow.js` calls `card`: the picture and the words a spanning head
    would print. A section whose head prints them already names no card (page kit §7.2).

    `body=False` is a lead whose page is the cover (§8.0): only what is left of it prints, so
    the video's words are not set a second time. `tail` is the line a preview adds, and a video
    prints none: the length over its still already names the time (plan §8.0).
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
                end_block=(
                    min(cut.end_block, state.cut_ends.get(feature.item_id, cut.end_block))
                    if cut is not None and cut.end_block is not None
                    else None
                ),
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
    note_items = _note_items(state, notes)
    if notes_first:
        items = [*[part for note in note_items for part in (gap(12), note)], *items]
    else:
        items = _with_notes(items, note_items)
    # Members print below the principal's whole stream (body, tail and notes), measured by
    # the furniture, never by this file: they never interrupt a piece's own parts.
    items.extend(also_items(state, feature))
    items.extend(_preview_items(state, feature))
    items.extend(_pairing_items(state, feature))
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
    # A story a desk will print is not filler for a cut: only the items left to More
    # may stand in this grid. Otherwise the same story appears twice (fullstory p4/p5).
    more_ids = {
        item_id
        for entry in state.plan.rundown_more
        for item_id in entry.item_ids
    }
    desk_printed = {
        item_id
        for desk in state.plan.desks
        for item_id in desk.item_ids
        if item_id not in more_ids
    }
    ids = [
        identifier
        for identifier in order[position + 1 :]
        if identifier in state.facts
        and identifier != feature.item_id
        and identifier not in desk_printed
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


def _mixed(state: Built, feature: Feature, item: ItemFacts, notes: Sequence[Note]) -> None:
    """Short articles and previews poured one after another, a rule between them (§7.2)."""
    if not state.sections or state.sections[-1].name != SECTION_MIXED:
        state.sections.append(
            make_section(state, name=SECTION_MIXED, section_id=SECTION_MIXED, items=())
        )
    mixed = state.sections[-1]
    items = list(mixed.items)
    if items:
        items.append(_separator(state.style))
    items.extend(
        _stream_of(
            state,
            feature,
            item,
            notes,
            card=lede(state.style, SECTION_MIXED).card_block,
            tail="cut-tail",
        )
    )
    state.sections[-1] = make_section(
        state,
        name=SECTION_MIXED,
        section_id=SECTION_MIXED,
        items=tuple(items),
        features=(*mixed.features, item.item_id),
    )


def _notices(state: Built) -> Notices:
    """The edition's run of notices, which `build()` sets before the first feature (§7.4)."""
    if state.notices is None:
        raise FlowError("the notices run is missing: build() sets it before the first feature")
    return state.notices


def _flush_notices(state: Built) -> None:
    """Place the run of notices the edition has collected so far (§7.4)."""
    _place(state, _notices(state).flush())


def _place(state: Built, drawn: Sequence[NoticeSection]) -> None:
    """Turn what a notice run drew into the builder's sections."""
    for one in drawn:
        state.sections.append(
            make_section(
                state,
                name=one.name,
                section_id=one.section_id,
                items=one.items,
                head=one.head,
                features=one.features,
                label=one.label,
            )
        )


def _rundown(state: Built) -> None:
    """Every item that is not a feature and not a pairing line (§7.3, "The rundown").

    The rundown is built as groups, not as one list of items: a page that falls short starts
    the rows of its own group before the rundown is reached (§7.4 step 6), so the rows left
    and the counts its heads print are only known when the pour gets here.
    """
    style = state.style
    width = min(RUNDOWN_BLOCK_PX, state.frame_width)
    groups: list[SectionGroup] = []
    feature_groups: dict[str, str] = {}
    for group in with_returned(state.plan, state.facts, state.returned):
        label = _label(style, f"sections.{group.group_id}", group.group_id)
        for item_id in group.item_ids:
            feature_groups[item_id] = label
        for item_id in group.features:
            feature_groups[item_id] = label
        ids = [
            item_id
            for item_id in group.item_ids
            if item_id not in state.paired and item_id in state.facts
        ]
        if not ids:
            continue
        groups.append(
            SectionGroup(
                label=label,
                rows=tuple(_rundown_row(state, item_id, group.group_id, width) for item_id in ids),
                head=_group_head(state, group.group_id, label, width),
            )
        )
    if not groups:
        return
    total = sum(len(group.rows) for group in groups)
    state.sections.append(
        make_section(
            state,
            name=SECTION_RUNDOWN,
            section_id=SECTION_RUNDOWN,
            items=(),
            groups=tuple(groups),
            head_of=_rundown_head(state),
            feature_groups=feature_groups,
            width_px=width,
            label=_label(style, "rundown.more", str(total)).replace("{n}", str(total)),
        )
    )


def _rundown_row(state: Built, item_id: str, group_id: str, width_px: int) -> Item:
    """One row of the rundown: its title, who it is by, and how long it takes."""
    return block_item(
        state.style,
        short_entry_block(state.facts[item_id], "rundown-row"),
        _values(state, state.facts[item_id]),
        width_px,
        state.cuts,
        type_scale=state.type_scale,
        item=state.facts[item_id],
        item_id=item_id,
        group_id=f"rundown:{group_id}",
    )


def _group_head(state: Built, group_id: str, label: str, width_px: int) -> Callable[[int], Item]:
    """The group's name and the number of its rows still to print, for that many rows."""

    keep = column_rule(state.style, "group_name").keep_with

    def head(count: int) -> Item:
        return block_item(
            state.style,
            "rundown-group",
            {
                "group.label": label,
                "group.count": _label(state.style, "rundown.count", "{n} items").replace(
                    "{n}", str(count)
                ),
            },
            width_px,
            state.cuts,
            type_scale=state.type_scale,
            group_id=f"rundown:{group_id}",
            keep_with=keep,
        )

    return head


def _rundown_head(state: Built) -> Callable[[int], tuple[Part, ...]]:
    """The section's own head: "The rundown" and how many rows it still holds."""

    def head(count: int) -> tuple[Part, ...]:
        words = _label(state.style, "rundown.more", str(count)).replace("{n}", str(count))
        block = block_item(
            state.style,
            "rundown-head",
            {"rundown.count": words},
            state.frame_width,
            state.cuts,
            type_scale=state.type_scale,
            group_id="rundown:head",
        )
        return block.parts

    return head


def _values(state: Built, item: ItemFacts) -> dict[str, str | Keyed]:
    """The slots a block may name about this item (page kit §5, "Needs").

    A reading item's length is what the settled ledger charges for the words this
    edition prints, not the source's full length. The source's own length stays a
    separate key and is not silently rewritten (ADR amendment 10 §1).
    """
    values = item_words(state.style, item)
    values["item.length"] = printed_length(state.style, state.plan, item)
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


def _separator(style: Style) -> Item:
    """A rule between two features in the mixed stream (§7.2): 24, a rule, 24."""
    return gap(style.tokens.spacing_px[3])


def _label(style: Style, key: str, default: str) -> str:
    """A word from the style's label table, or the default when the style has none."""
    return style.labels.get(key, default)
