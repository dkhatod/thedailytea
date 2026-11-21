"""The edition as sections, in reading order: page kit §7.2's list before the pour.

`flow.js`'s `buildSections` is the reference. A section is an optional head and a stream of
column items. Heads stay whole except an oversized lead, which continues at measured lines.
The lead goes first, then each feature prints as an article, a notice, an album or a piece of
the mixed stream, chosen by the style's own
section rules (`Style.section_for`), never by a constant here. Notices are arranged before
they are placed (§7.4), notes are numbered through the edition in page order, and a paired
item prints as one line after the feature it belongs to.

The numbers this file uses — the space between two items, the shape of a notice run — come
from the style's spacing and `notices` rules. It chooses no size.
"""

from __future__ import annotations

from collections.abc import Callable, Mapping, Sequence
from dataclasses import dataclass, field, replace

from app.curated.contracts.common import Reason
from app.curated.contracts.editorial import DeskPlan, EditorialPlan, Feature
from app.curated.contracts.facts import ItemFacts, Picture
from app.curated.contracts.style import SectionDef, Style, TypeScale
from app.curated.typeset import Cut

from .blocks import BlockContext, Part, height_of, is_video, render
from .columns import Item
from .errors import FlowError
from .exhibit import Exhibit, story_exhibit, story_head, suite_exhibit, suite_head
from .leadhead import Note, head_parts, lead_head, note_item
from .notices import Notices, NoticeSection
from .pairing import pairing_items
from .pieces import (
    block_item,
    body_items,
    box_of,
    column_rule,
    gap,
    item_words,
    length_label,
    src_key,
)
from .returned import with_returned

#: The width of the rundown's one block: `magazine.html`'s `.groups{max-width:520px}`, which is
#: where its 58 px row is measured (a title stands on one line there; at a 306 px column it
#: wraps and the row grows). A narrower frame pours the block at its own width (§5, §8.0).
RUNDOWN_BLOCK_PX = 520

#: What a feature prints as. The style's section rules decide; these are the cases.
SECTION_LEAD = "lead"
SECTION_ARTICLE = "article"
SECTION_MIXED = "mixed"
SECTION_RUNDOWN = "rundown"
SECTION_DESK = "desk"


@dataclass(frozen=True)
class SectionGroup:
    """One named group of the rundown, kept whole until the pour reaches the rundown.

    A page that falls short starts up to twelve of its own group's rows on itself
    (page kit §7.4 step 6), so which rows the rundown prints, and the number its group head
    shows, are only known after the pages before it are filled. `head(n)` prints the group's
    head for the `n` rows still to come; every row carries the same `group_id`.
    """

    label: str
    rows: tuple[Item, ...]
    head: Callable[[int], Item]


@dataclass(frozen=True)
class Section:
    """One section of the edition: its head (if any) and the items poured after it.

    A section that is materialised when it is poured states `groups` instead of `items`: the
    rundown is the one, because a short page before it may take rows out of it (§7.4 step 6).
    `head_of(n)` then prints its head for the `n` rows it still holds, and `feature_groups`
    says which group each of the edition's features belongs to, which is the key the filler
    matches on.
    """

    name: str
    section_id: str
    items: tuple[Item, ...]
    head: tuple[Part, ...] = ()
    features: tuple[str, ...] = ()
    rids: tuple[str, ...] = ()
    label: str = ""
    starts_page: bool = False
    stock: bool = False
    stream: bool = True
    head_below_px: int = 0
    """The space a section's head leaves under itself before its first item (§7.2): the lead
    and an article state 24 px (`flow.js`'s `leadHead.below` / `longHead.below`), a notice 0."""
    groups: tuple[SectionGroup, ...] = ()
    head_of: Callable[[int], tuple[Part, ...]] | None = None
    feature_groups: Mapping[str, str] = field(default_factory=dict)
    width_px: int | None = None
    """The width of the one column this section pours into, where it is one block and not the
    frame's columns: the rundown's 520 px `groups` block (§5). None pours the frame's columns."""
    desk_id: str | None = None
    """The owning desk, or None for legacy sections; tempo never crosses its boundary."""
    pages: object | None = None
    """The page compositor filling this section (`flow/compose_page.py`), or None.

    A department that prints in a page format is composed, not poured: the filler hands the
    pour one item a page, already filled to the foot (`flow/compose_page.place`). The type is
    `PageFiller`, which is written here as `object` because `sections` builds sections and
    does not compose pages; `pour` is the one caller and it imports the compositor.
    """
    finding: Reason | None = None
    """What this section had to choose rather than refuse, as a structured reason. A composed
    department states the page template it printed in here (`layout`/`page.template`), and the
    edition collects it beside its glyph and arrangement reasons (`book._layout_findings`).
    """

    def item_count(self) -> int:
        """Every item this section can print, whether it holds them or builds them later."""
        return len(self.items) + sum(len(group.rows) for group in self.groups)


@dataclass
class _Built:
    """The working state while the sections are built: notes, pairings, the notice run."""

    style: Style
    plan: EditorialPlan
    facts: Mapping[str, ItemFacts]
    cuts: Mapping[str, Cut]
    frame_width: int
    column_width: int
    gutter_px: int
    scale: float
    notes: int = 0
    paired: set[str] = field(default_factory=set)
    sections: list[Section] = field(default_factory=list)
    notices: Notices | None = None
    lead_picture: Picture | None = None
    lead_picture_stated: bool = False
    type_scale: TypeScale = field(default_factory=TypeScale)
    pairing_on_cover: bool = False
    #: Paired items the cover did not hold: the rundown prints them as ordinary rows.
    returned: list[str] = field(default_factory=list)
    #: The frame's column widths, in order: a row spans them (DK0404).
    column_widths: tuple[int, ...] = ()
    #: The arrangement each department prints in, by desk id (`arrange.py` chooses it).
    arrangements: Mapping[str, str] = field(default_factory=dict)
    #: The page template each department prints in, by desk id (`arrange.py` searches them).
    #: A desk the map does not name keeps `deskflow.TEMPLATE_ORDER`'s first that fits.
    templates: Mapping[str, str] = field(default_factory=dict)
    #: The judged cast pages each crowned department crowns, by page number and item id
    #: (`arrange.py` names them from the equal-form paper; `crown.CrownedFiller` prints them).
    crowns: Mapping[int, str] = field(default_factory=dict)
    #: The desk being printed, or None on the legacy path: every section it makes carries it,
    #: so tempo never yields across a desk boundary (the owner's decision, 16 November).
    desk_id: str | None = None
    #: The picture addresses the paper has already drawn, by host and path (`pieces.src_key`):
    #: a picture appears once in an edition, and a continuation draws the item's second
    #: picture or none (the owner's rule, 17 November). Everything that prints a picture
    #: records it here, so the lead's head and its body cannot draw one file twice.
    drawn: set[str] = field(default_factory=set)


def lead_on_cover(style: Style, plan: EditorialPlan, facts: Mapping[str, ItemFacts]) -> bool:
    """Whether the lead prints on the cover alone: the style gives its kind a head of its own."""
    item = facts.get(plan.lead) if plan.lead is not None else None
    if item is None:
        return False
    section = _lede(style, SECTION_LEAD)
    return _head_name(style, section, item) != section.head_block


def build(
    style: Style,
    plan: EditorialPlan,
    facts: Mapping[str, ItemFacts],
    cuts: Mapping[str, Cut],
    *,
    frame_width: int,
    column_width: int,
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
) -> list[Section]:
    """The edition's sections, in the reading order the editorial plan gives.

    `drawn` is the registry of picture addresses the edition claims before it builds: the cover
    is page one, so the still it prints is claimed first and the body defers to it (§15 rule 8).
    """
    state = _Built(
        style=style,
        plan=plan,
        facts=facts,
        cuts=cuts,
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
    )
    state.notices = Notices(
        style=style,
        cuts=cuts,
        frame_width=frame_width,
        column_width=column_width,
        gutter_px=gutter_px,
        scale=scale,
        pairing=lambda feature: _pairing_items(state, feature),
        drawn=state.drawn,
    )
    from .deskflow import build_desks, print_features

    if plan.desks:
        # The paper prints desks: each one in the plan's order, in its own format (§8.0).
        build_desks(state)
        # A desk that holds a suite of three pictured items stages them as one exhibit, then
        # its own pages print the rest. The post-pass is here because the desk's material is
        # only known after it is built, and the plate is a section head, not a desk rule.
        _stage_exhibits(state)
        return state.sections
    if plan.kind == "rundown":
        # A rundown edition prints no lead and no feature: cover, then the day's rows (§8.0).
        _rundown(state)
        return state.sections
    print_features(state, _ordered(plan))
    _flush_notices(state)
    _rundown(state)
    return state.sections


def _section(state: _Built, **fields: object) -> Section:
    """One section of the edition, owned by the desk the builder is printing for.

    The desk is stamped here and nowhere else: a section without it would let tempo yield
    across a desk boundary, which the owner's decision of 16 November forbids.
    """
    return Section(**{**fields, "desk_id": state.desk_id})  # type: ignore[arg-type]


def _ordered(plan: EditorialPlan) -> list[Feature]:
    """The lead first, then the features in the plan's order.

    Only an edition reaches this: a rundown edition names no lead (§8.0).
    """
    if plan.lead is None:
        raise FlowError("the plan names no lead, so it is not an edition the builder orders")
    features = {feature.item_id: feature for feature in plan.features}
    lead = features[plan.lead]
    return [lead, *(f for f in plan.features if f.item_id != lead.item_id)]


def _section_id(style: Style, feature: Feature, item: ItemFacts) -> str:
    """Which section prints this feature, by the style's own rule (§2.10)."""
    minutes = item.length.value if item.length is not None else None
    try:
        return style.section_for(item.kind, feature.mode, minutes).section_id
    except KeyError as error:
        if feature.mode == "notice" and SECTION_MIXED in style.sections:
            # A notice the style states no head for prints in the mixed stream: a notice is a
            # short item, and the stream is where a short item goes (§7.2). The paper prints
            # every item the editor chose, so a missing head is never a stopped paper.
            return SECTION_MIXED
        raise FlowError(
            f"the style has no section rule for a {feature.mode} {item.kind}"
        ) from error


def _head_name(style: Style, section: SectionDef, item: ItemFacts) -> str | None:
    """The block that prints this item as this section's head (`head_blocks` by kind).

    A video never prints as an article: the style gives the lead and the article sections a
    `watch` head for it (page kit §5, the owner's decision of 16 November).
    """
    name = section.head_blocks.get(item.kind)
    if name is not None and name in style.blocks:
        return name
    return section.head_block


def _lede(style: Style, section_id: str) -> SectionDef:
    section = style.sections.get(section_id)
    if section is None:
        raise FlowError(f"the style has no `{section_id}` section")
    return section


def _lead(state: _Built, feature: Feature, item: ItemFacts, notes: Sequence[Note]) -> None:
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
    section = _lede(style, SECTION_LEAD)
    name = _head_name(style, section, item)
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
            _section(
                state,
                name=SECTION_LEAD,
                section_id=SECTION_LEAD,
                items=tuple(items),
                stream=section.stream,
            )
        )
        return
    exhibit = story_exhibit(item, _lead_drawn(state, item))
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
        )
        _record_drawn(state, head)
        items = _stream_of(
            state,
            feature,
            item,
            notes,
            card=None,
            tail="preview-tail",
            notes_first=True,
        )
        state.sections.append(
            _section(
                state,
                name=SECTION_LEAD,
                section_id=SECTION_LEAD,
                items=tuple(items),
                head=tuple(head),
                features=(item.item_id,),
                label=length_label(state.style, item),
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
    _record_drawn(state, head)
    # The lead's head already prints its picture and its words, so its stream has no card.
    items = _stream_of(
        state,
        feature,
        item,
        () if railed else notes,
        card=None,
        tail="preview-tail",
        notes_first=not railed,
    )

    state.sections.append(
        _section(
            state,
            name=SECTION_LEAD,
            section_id=SECTION_LEAD,
            items=tuple(items),
            head=tuple(head),
            features=(item.item_id,),
            label=length_label(style, item),
            starts_page=section.starts_page,
            stock=section.starts_page,
            stream=section.stream,
            head_below_px=style.tokens.spacing_px[2],
        )
    )


def _lead_drawn(state: _Built, item: ItemFacts) -> set[str]:
    """The registry the lead's plate reads: what is drawn, plus the cover's reserved still.

    The lead's own picture belongs to the cover (the opener takes the item's second picture,
    the owner's decision of 16 November), so the exhibit never takes it even when the cover
    prints no file: the story's plate is made of the pictures a reader has not seen.
    """
    drawn = set(state.drawn)
    if item.picture is not None:
        drawn.add(src_key(item.picture.url))
    return drawn


def _article(state: _Built, feature: Feature, item: ItemFacts, notes: Sequence[Note]) -> None:
    """A full article long enough to take a spanning head (page kit §7.2)."""
    style = state.style
    section = _lede(style, SECTION_ARTICLE)
    exhibit = story_exhibit(item, state.drawn)
    if exhibit is not None:
        head = story_head(
            style,
            state.cuts,
            item,
            exhibit,
            block_name=_head_name(style, section, item),
            width_px=state.frame_width,
            gutter_px=state.gutter_px,
            scale=state.scale,
            type_scale=state.type_scale,
            mode="article",
            feature=feature,
        )
    else:
        head = head_parts(
            state.style,
            state.cuts,
            _head_name(state.style, section, item),
            item,
            width_px=state.frame_width,
            feature=feature,
            scale=state.scale,
            values=_values(state, item),
        )
    _record_drawn(state, head)
    items = _stream_of(state, feature, item, notes, card=section.card_block)
    state.sections.append(
        _section(
            state,
            name=SECTION_ARTICLE,
            section_id=SECTION_ARTICLE,
            items=tuple(items),
            head=tuple(head),
            features=(item.item_id,),
            label=length_label(style, item),
            stream=section.stream,
            head_below_px=style.tokens.spacing_px[2],
            finding=exhibit.reason() if exhibit is not None else None,
        )
    )


def _stream_of(
    state: _Built,
    feature: Feature,
    item: ItemFacts,
    notes: Sequence[Note],
    *,
    card: str | None,
    tail: str | None = None,
    notes_first: bool = False,
    body: bool = True,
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
    # A preview closes on a tail that states the minutes (`preview-tail`): the card above it
    # does not print them a second time (§15 rule 7, no line repeats a length; rule 11 keeps
    # the minutes, once). Two meta lines saying "52 min read" is the loose metadata the
    # p. 16 shot showed (DK0411).
    tailed = tail is not None and feature.mode != "full" and not is_video(item)
    if card is not None:
        items.extend(_card_of(state, item, card, length=not tailed))
    if body and item.body:
        items.extend(_body(state, feature, item))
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
                    _values(state, item),
                    state.column_width,
                    state.cuts,
                    type_scale=state.type_scale,
                    item=item,
                    item_id=item.item_id,
                    group_id="tail",
                )
            )
    note_items = _note_items(state, notes)
    if notes_first:
        items = [*[part for note in note_items for part in (gap(12), note)], *items]
    else:
        items = _with_notes(items, note_items)
    items.extend(_pairing_items(state, feature))
    return items


def _card_of(state: _Built, item: ItemFacts, block_name: str, *, length: bool = True) -> list[Item]:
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
    if not parts:
        return []
    # A card whose picture is already on a page prints its words alone (the owner's rule, 17
    # November): the card of the second item to carry one file is not a second picture.
    parts = [
        part for part in parts if part.type != "picture" or src_key(part.src) not in state.drawn
    ]
    _record_drawn(state, parts)
    keep = column_rule(style, "title_block").keep_with
    # No item id on the card: the browser's card is the feature's words, not a block or a
    # row, and the page names the feature it prints in `feats` (contract, `Page.feats`).
    return [box_of(parts, keep_with=keep, group_id="card"), gap(12)]


def _body(state: _Built, feature: Feature, item: ItemFacts) -> list[Item]:
    """The item's body as column items: all of it, or the opening paragraphs of a preview."""
    if feature.mode == "full":
        return body_items(
            state.style,
            item,
            state.cuts,
            state.column_width,
            state.type_scale,
            drawn=state.drawn,
        )
    count = _preview_paragraphs(state.style, item, state.scale)
    return body_items(
        state.style,
        item.model_copy(update={"body": item.body[:count]}),
        state.cuts,
        state.column_width,
        state.type_scale,
        drawn=state.drawn,
    )


def _record_drawn(state: _Built, parts: Sequence[Part]) -> None:
    """Note the pictures a rendered block prints, so no page draws one file twice."""
    for part in parts:
        if part.type == "picture" and part.src:
            state.drawn.add(src_key(part.src))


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


def _preview_paragraphs(style: Style, item: ItemFacts, scale: float) -> int:
    """How many paragraphs a preview prints: the style's row, one more or one fewer."""
    base = int(style.fit.moves[2].params.get("preview_paragraphs", 3))
    count = base + (1 if scale > 0.25 else -1 if scale < -0.25 else 0)
    paragraphs = 0
    for block in item.body:
        if block.kind != "paragraph":
            break
        paragraphs += 1  # a preview keeps its opening paragraphs and stops at a heading
    return max(1, min(count, paragraphs))


def _mixed(state: _Built, feature: Feature, item: ItemFacts, notes: Sequence[Note]) -> None:
    """Short articles and previews poured one after another, a rule between them (§7.2)."""
    if not state.sections or state.sections[-1].name != SECTION_MIXED:
        state.sections.append(
            _section(state, name=SECTION_MIXED, section_id=SECTION_MIXED, items=())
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
            card=_lede(state.style, SECTION_MIXED).card_block,
            tail="preview-tail",
        )
    )
    state.sections[-1] = _section(
        state,
        name=SECTION_MIXED,
        section_id=SECTION_MIXED,
        items=tuple(items),
        features=(*mixed.features, item.item_id),
    )


def _notices(state: _Built) -> Notices:
    """The edition's run of notices, which `build()` sets before the first feature (§7.4)."""
    if state.notices is None:
        raise FlowError("the notices run is missing: build() sets it before the first feature")
    return state.notices


def _flush_notices(state: _Built) -> None:
    """Place the run of notices the edition has collected so far (§7.4)."""
    _place(state, _notices(state).flush())


def _place(state: _Built, drawn: Sequence[NoticeSection]) -> None:
    """Turn what a notice run drew into the builder's sections."""
    for one in drawn:
        state.sections.append(
            _section(
                state,
                name=one.name,
                section_id=one.section_id,
                items=one.items,
                head=one.head,
                features=one.features,
                label=one.label,
            )
        )


def _stage_exhibits(state: _Built) -> None:
    """Stage each desk's first suite as one exhibit, and leave the rest of the desk to print.

    A suite is three pictured items one desk holds that share a creator id or a series id
    (`exhibit.suite_exhibit`). The plate is a section head, so it prints at the desk's own
    reading order; the three items leave the desk's pages and their titles and lengths print
    in the keyed index under the plate. A suite that names a feature is left alone: a
    feature's own section is the desk flow's to print, and the exhibit never re-ranks the
    editor. The desk's opener, when its first section carries one, moves onto the plate, so
    the department still names itself above the pictures.
    """
    if not state.plan.desks:
        return
    for desk in state.plan.desks:
        # A Screening Room desk is a program, not a plate: its rank 1 draws a marquee, and a
        # suite staged over it would take that marquee and re-rank the slate.
        if desk.format == "watch_grid":
            continue
        indices = [
            index for index, section in enumerate(state.sections) if section.desk_id == desk.desk_id
        ]
        if not indices:
            continue
        exhibit = suite_exhibit(
            [item_id for item_id in _desk_order(state, desk) if item_id not in state.paired],
            state.facts,
            state.drawn,
        )
        if exhibit is None:
            continue
        if _prints_as_feature(state.sections[indices[0] : indices[-1] + 1], exhibit):
            # A suite that the desk printed as its own feature section is left alone: that
            # section is the desk flow's, and the exhibit never re-ranks the editor.
            continue
        if _crowns_a_suite(state.sections[indices[0] : indices[-1] + 1], exhibit):
            # A judged cast's crown is the arrangement search's choice; the exhibit does not
            # take a crowned item out from under it.
            continue
        first = state.sections[indices[0]]
        opener = tuple(
            part for part in first.head if (part.group_id or "") == f"desk:{desk.desk_id}"
        )
        gap = state.style.tokens.spacing_px[2] if opener else 0
        head = [
            *opener,
            *suite_head(
                state.style,
                state.cuts,
                exhibit,
                state.facts,
                state.frame_width,
                top_px=height_of(opener) + gap,
                desk_id=desk.desk_id,
            ),
        ]
        _record_drawn(state, head)
        spare = set(exhibit.item_ids)
        saved = state.desk_id
        state.desk_id = desk.desk_id
        built: list[Section] = []
        for index, section in enumerate(state.sections):
            if index == indices[0]:
                built.append(
                    _section(
                        state,
                        name="exhibit",
                        section_id="exhibit",
                        items=(),
                        head=tuple(head),
                        finding=exhibit.reason(),
                    )
                )
            if section.desk_id == desk.desk_id:
                section = _without(section, spare)
                if index == indices[0] and opener:
                    section = replace(
                        section, head=tuple(part for part in section.head if part not in opener)
                    )
            built.append(section)
        state.desk_id = saved
        state.sections[:] = built


def _desk_order(state: _Built, desk: DeskPlan) -> list[str]:
    """Every item the desk owns, in the plan's reading order, once each."""
    owned = set(desk.item_ids)
    order = [*state.plan.order, *owned]
    seen: set[str] = set()
    out: list[str] = []
    for item_id in order:
        if item_id in owned and item_id not in seen and item_id in state.facts:
            seen.add(item_id)
            out.append(item_id)
    return out


def _prints_as_feature(sections: Sequence[Section], exhibit: Exhibit) -> bool:
    """Whether the desk printed one of the suite's items as its own feature section."""
    ids = set(exhibit.item_ids)
    return any(ids.intersection(section.features) for section in sections)


def _crowns_a_suite(sections: Sequence[Section], exhibit: Exhibit) -> bool:
    """Whether the arrangement search crowned one of the suite's items on this desk."""
    ids = set(exhibit.item_ids)
    for section in sections:
        crowns = getattr(section.pages, "crowns", None)
        if crowns and ids.intersection(crowns.values()):
            return True
    return False


def _without(section: Section, ids: set[str]) -> Section:
    """The section without the suite's items: its pages, its rows and a rundown's groups."""
    pages = section.pages
    if pages is not None and hasattr(pages, "ids"):
        # `Section.pages` states the compositor as `object` (this module builds sections and
        # does not compose pages), so the one field read here is named by the guard above.
        pages = replace(pages, ids=tuple(one for one in pages.ids if one not in ids))  # type: ignore[arg-type]
    groups = tuple(
        replace(group, rows=tuple(row for row in group.rows if row.item_id not in ids))
        for group in section.groups
    )
    return replace(
        section,
        pages=pages,
        groups=groups,
        items=tuple(item for item in section.items if item.item_id not in ids),
    )


def _rundown(state: _Built) -> None:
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
        _section(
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


def _rundown_row(state: _Built, item_id: str, group_id: str, width_px: int) -> Item:
    """One row of the rundown: its title, who it is by, and how long it takes."""
    return block_item(
        state.style,
        "rundown-row",
        _values(state, state.facts[item_id]),
        width_px,
        state.cuts,
        type_scale=state.type_scale,
        item=state.facts[item_id],
        item_id=item_id,
        group_id=f"rundown:{group_id}",
    )


def _group_head(state: _Built, group_id: str, label: str, width_px: int) -> Callable[[int], Item]:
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


def _rundown_head(state: _Built) -> Callable[[int], tuple[Part, ...]]:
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


def _values(state: _Built, item: ItemFacts) -> dict[str, str]:
    """The slots a block may name about this item (page kit §5, "Needs")."""
    return item_words(state.style, item)


def _note_items(state: _Built, notes: Sequence[Note]) -> list[Item]:
    """The margin notes that follow a feature, one item each (§5 margin note)."""
    return [note_item(state.style, state.cuts, state.column_width, note) for note in notes]


def _pairing_items(state: _Built, feature: Feature) -> list[Item]:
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
    )


def _separator(style: Style) -> Item:
    """A rule between two features in the mixed stream (§7.2): 24, a rule, 24."""
    return gap(style.tokens.spacing_px[3])


def _label(style: Style, key: str, default: str) -> str:
    """A word from the style's label table, or the default when the style has none."""
    return style.labels.get(key, default)
