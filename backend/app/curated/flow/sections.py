"""The edition as sections, in reading order: page kit §7.2's list before the pour.

`flow.js`'s `buildSections` is the reference. A section is an optional head that cannot
break and a stream of column items; the lead goes first, then each feature prints as an
article, a notice, an album or a piece of the mixed stream, chosen by the style's own
section rules (`Style.section_for`), never by a constant here. Notices are arranged before
they are placed (§7.4), notes are numbered through the edition in page order, and a paired
item prints as one line after the feature it belongs to.

The numbers this file uses — the space between two items, the shape of a notice run — come
from the style's spacing and `notices` rules. It chooses no size.
"""

from __future__ import annotations

from collections.abc import Mapping, Sequence
from dataclasses import dataclass, field, replace

from app.curated.contracts.editorial import EditorialPlan, Feature, Pairing
from app.curated.contracts.facts import ItemFacts
from app.curated.contracts.style import SectionDef, Style
from app.curated.typeset import Cut

from .blocks import BlockContext, Part, render
from .columns import Item
from .errors import FlowError
from .pieces import block_item, body_items, box_of, column_rule, gap, item_words

#: What a feature prints as. The style's section rules decide; these are the cases.
SECTION_LEAD = "lead"
SECTION_ARTICLE = "article"
SECTION_MIXED = "mixed"
SECTION_RUNDOWN = "rundown"


@dataclass(frozen=True)
class Note:
    """One reason, as the paper prints it: its number, its sentence, and its control."""

    n: int
    item_id: str
    sentence: str
    control: str


@dataclass(frozen=True)
class Section:
    """One section of the edition: its head (if any) and the items poured after it."""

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


@dataclass
class _Built:
    """The working state while the sections are built: notes, pairings, the notice run."""

    style: Style
    plan: EditorialPlan
    facts: Mapping[str, ItemFacts]
    cuts: Mapping[str, Cut]
    frame_width: int
    column_width: int
    scale: float
    notes: int = 0
    paired: set[str] = field(default_factory=set)
    sections: list[Section] = field(default_factory=list)
    run: list[tuple[Feature, ItemFacts, list[Note]]] = field(default_factory=list)


def build(
    style: Style,
    plan: EditorialPlan,
    facts: Mapping[str, ItemFacts],
    cuts: Mapping[str, Cut],
    *,
    frame_width: int,
    column_width: int,
    scale: float = 0.0,
) -> list[Section]:
    """The edition's sections, in the reading order the editorial plan gives."""
    state = _Built(
        style=style,
        plan=plan,
        facts=facts,
        cuts=cuts,
        frame_width=frame_width,
        column_width=column_width,
        scale=scale,
    )
    ordered = _ordered(plan)
    for index, feature in enumerate(ordered):
        item = facts.get(feature.item_id)
        if item is None:
            raise FlowError(f"the plan features `{feature.item_id}`, which the facts lack")
        notes = _notes(state, feature)
        if index == 0:
            _lead(state, feature, item, notes)
        elif _section_id(style, feature, item) == SECTION_ARTICLE:
            _flush_run(state)
            _article(state, feature, item, notes)
        elif not item.body:
            _notices(state, feature, item, notes)
        else:
            _flush_run(state)
            _mixed(state, feature, item, notes)
    _flush_run(state)
    _rundown(state)
    return state.sections


def _ordered(plan: EditorialPlan) -> list[Feature]:
    """The lead first, then the features in the plan's order."""
    features = {feature.item_id: feature for feature in plan.features}
    lead = features[plan.lead]
    return [lead, *(f for f in plan.features if f.item_id != lead.item_id)]


def _section_id(style: Style, feature: Feature, item: ItemFacts) -> str:
    """Which section prints this feature, by the style's own rule (§2.10)."""
    minutes = item.length.value if item.length is not None else None
    try:
        return style.section_for(item.kind, feature.mode, minutes).section_id
    except KeyError as error:
        raise FlowError(
            f"the style has no section rule for a {feature.mode} {item.kind}"
        ) from error


def _lede(style: Style, section_id: str) -> SectionDef:
    section = style.sections.get(section_id)
    if section is None:
        raise FlowError(f"the style has no `{section_id}` section")
    return section


def _lead(state: _Built, feature: Feature, item: ItemFacts, notes: Sequence[Note]) -> None:
    """The lead: its head across the columns, then its body poured after it."""
    style = state.style
    section = _lede(style, SECTION_LEAD)
    head = _head(state, section.head_block, item, width=state.frame_width)
    # The lead's head already prints its picture and its words, so its stream has no card.
    # Its notes stand at the head, beside the picture in `flow.js` and above the body here:
    # the block grammar cannot yet print a rail of notes inside a head (page kit §11).
    items = _stream_of(
        state, feature, item, notes, card=None, tail="preview-tail", notes_first=True
    )
    state.sections.append(
        Section(
            name=SECTION_LEAD,
            section_id=SECTION_LEAD,
            items=tuple(items),
            head=tuple(head),
            features=(item.item_id,),
            label=_length(style, item),
            starts_page=section.starts_page,
            stock=section.starts_page,
            stream=section.stream,
        )
    )


def _article(state: _Built, feature: Feature, item: ItemFacts, notes: Sequence[Note]) -> None:
    """A full article long enough to take a spanning head (page kit §7.2)."""
    style = state.style
    section = _lede(style, SECTION_ARTICLE)
    head = _head(state, section.head_block, item, width=state.frame_width)
    items = _stream_of(state, feature, item, notes, card=section.card_block)
    state.sections.append(
        Section(
            name=SECTION_ARTICLE,
            section_id=SECTION_ARTICLE,
            items=tuple(items),
            head=tuple(head),
            features=(item.item_id,),
            label=_length(style, item),
            stream=section.stream,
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
) -> list[Item]:
    """A feature's own stream: its card, its body (full or preview), its notes, its pairing.

    The card is what `flow.js` calls `card`: the picture and the words a spanning head
    would print. A section whose head prints them already names no card (page kit §7.2).
    """
    style = state.style
    items: list[Item] = []
    if card is not None:
        items.extend(_card_of(state, item, card))
    if item.body:
        items.extend(_body(state, feature, item))
        if feature.mode != "full" and tail is not None:
            items.append(gap(12))
            items.append(
                block_item(
                    style,
                    tail,
                    _values(state, item),
                    state.column_width,
                    state.cuts,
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


def _card_of(state: _Built, item: ItemFacts, block_name: str) -> list[Item]:
    """The block that opens a feature's stream, and the 12 px under it (flow.js `card`).

    A block whose parts all print nothing (an article with no picture names a card that is
    only a picture) opens nothing: the stream starts at its body.
    """
    style = state.style
    parts = render(
        style,
        block_name,
        BlockContext(values=_values(state, item), item=item),
        state.column_width,
        state.cuts,
    )
    if not parts:
        return []
    keep = column_rule(style, "title_block").keep_with
    # No item id on the card: the browser's card is the feature's words, not a block or a
    # row, and the page names the feature it prints in `feats` (contract, `Page.feats`).
    return [box_of(parts, keep_with=keep, group_id="card"), gap(12)]


def _body(state: _Built, feature: Feature, item: ItemFacts) -> list[Item]:
    """The item's body as column items: all of it, or the opening paragraphs of a preview."""
    if feature.mode == "full":
        return body_items(state.style, item, state.cuts, state.column_width)
    count = _preview_paragraphs(state.style, item, state.scale)
    return body_items(
        state.style,
        item.model_copy(update={"body": item.body[:count]}),
        state.cuts,
        state.column_width,
    )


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
        state.sections.append(Section(name=SECTION_MIXED, section_id=SECTION_MIXED, items=()))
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
    state.sections[-1] = Section(
        name=SECTION_MIXED,
        section_id=SECTION_MIXED,
        items=tuple(items),
        features=(*mixed.features, item.item_id),
    )


def _notices(state: _Built, feature: Feature, item: ItemFacts, notes: Sequence[Note]) -> None:
    """A notice or an album: arranged into runs and pairs before it is placed (§7.4)."""
    if _is_album(item):
        _flush_run(state)
        _one_notice(state, (feature, item, list(notes)), album=True)
        return
    if state.run and _shape(state.run[-1][1]) != _shape(item):
        _flush_run(state)
    state.run.append((feature, item, list(notes)))


def _flush_run(state: _Built) -> None:
    """Odd run: the first notice is the feature notice; the rest go in pairs (§7.4)."""
    run, state.run = state.run, []
    index = 0
    if len(run) % 2:
        _one_notice(state, run[0], album=False)
        index = 1
    while index < len(run):
        pair = run[index : index + 2]
        _notice_pair(state, pair)
        index += 2


def _one_notice(
    state: _Built, entry: tuple[Feature, ItemFacts, list[Note]], *, album: bool
) -> None:
    feature, item, notes = entry
    head = block_item(
        state.style,
        _notice_block(state.style, item),
        _values(state, item),
        state.frame_width,
        state.cuts,
        item=item,
        item_id=item.item_id,
        group_id=f"notice:{item.item_id}",
        rows=_tracks(item),
    )
    items = [head, *_note_items(state, notes), *_pairing_items(state, feature)]
    state.sections.append(
        Section(
            name="album" if album else "notices",
            section_id="album" if album else "notices",
            items=tuple(items),
            features=(item.item_id,),
            label=_length(state.style, item),
        )
    )


def _notice_pair(state: _Built, pair: Sequence[tuple[Feature, ItemFacts, list[Note]]]) -> None:
    """Two notices of one shape side by side, tops level (§7.2, §7.4)."""
    items: list[Item] = []
    for feature, item, notes in pair:
        head = block_item(
            state.style,
            _notice_block(state.style, item),
            _values(state, item),
            state.column_width,
            state.cuts,
            item=item,
            item_id=item.item_id,
            group_id=f"notice:{item.item_id}",
            rows=_tracks(item),
        )
        items.extend([head, *_note_items(state, notes), *_pairing_items(state, feature)])
    state.sections.append(
        Section(
            name="notices",
            section_id="notices",
            items=tuple(items),
            features=tuple(entry[1].item_id for entry in pair),
        )
    )


def _rundown(state: _Built) -> None:
    """Every item that is not a feature and not a pairing line (§7.3, "The rundown")."""
    style = state.style
    rows: list[Item] = []
    total = 0
    for group in state.plan.rundown:
        ids = [
            item_id
            for item_id in group.item_ids
            if item_id not in state.paired and item_id in state.facts
        ]
        if not ids:
            continue
        total += len(ids)
        if rows:
            rows.append(gap(style.tokens.spacing_px[2]))
        rows.append(
            block_item(
                style,
                "rundown-group",
                {
                    "group.label": _label(style, f"sections.{group.group_id}", group.group_id),
                    "group.count": _label(style, "rundown.count", "{n} items").replace(
                        "{n}", str(len(ids))
                    ),
                },
                state.column_width,
                state.cuts,
                group_id=f"rundown:{group.group_id}",
            )
        )
        for item_id in ids:
            item = state.facts[item_id]
            rows.append(
                block_item(
                    style,
                    "rundown-row",
                    _values(state, item),
                    state.column_width,
                    state.cuts,
                    item=item,
                    item_id=item_id,
                    group_id=f"rundown:{group.group_id}",
                )
            )
    if not rows:
        return
    head = block_item(
        style,
        "rundown-head",
        {"rundown.count": _label(style, "rundown.more", str(total)).replace("{n}", str(total))},
        state.frame_width,
        state.cuts,
        group_id="rundown:head",
    )
    state.sections.append(
        Section(
            name=SECTION_RUNDOWN,
            section_id=SECTION_RUNDOWN,
            items=tuple(rows),
            head=tuple(head.parts),
            rids=tuple(
                primitive_item for row in rows if (primitive_item := row.item_id) is not None
            ),
            label=_label(style, "rundown.more", str(total)).replace("{n}", str(total)),
        )
    )


def _head(state: _Built, block_name: str | None, item: ItemFacts, *, width: int) -> list[Part]:
    """A section's head block, rendered at the width it spans."""
    if block_name is None:
        raise FlowError("the section has no head block")
    return render(
        state.style,
        block_name,
        _context(state, item),
        width,
        state.cuts,
    )


def _context(state: _Built, item: ItemFacts):
    from .blocks import BlockContext

    return BlockContext(values=_values(state, item), item=item)


def _values(state: _Built, item: ItemFacts) -> dict[str, str]:
    """The slots a block may name about this item (page kit §5, "Needs")."""
    return item_words(state.style, item)


def _note_items(state: _Built, notes: Sequence[Note]) -> list[Item]:
    """The margin notes that follow a feature, one item each (§5 margin note)."""
    out: list[Item] = []
    for note in notes:
        out.append(
            block_item(
                state.style,
                "margin-note",
                {
                    "note.n": str(note.n),
                    "note.sentence": note.sentence,
                    "note.control": note.control,
                },
                state.column_width,
                state.cuts,
                item_id=note.item_id,
                group_id=f"note:{note.n}",
                note_n=note.n,
            )
        )
    return out


def _pairing_items(state: _Built, feature: Feature) -> list[Item]:
    """The pairing line that follows a feature, when the editor made one (§5 pairing)."""
    pairing = next((p for p in state.plan.pairings if p.feature_id == feature.item_id), None)
    if pairing is None:
        return []
    for item_id in pairing.item_ids:
        state.paired.add(item_id)
    rows = [
        "  ".join(part for part in (facts.title, _length(state.style, facts)) if part)
        for item_id in pairing.item_ids
        if (facts := state.facts.get(item_id)) is not None
    ]
    if not rows:
        return []
    return [
        block_item(
            state.style,
            "pairing",
            {"pairing.who": _pairing_who(state, feature, pairing)},
            state.column_width,
            state.cuts,
            item_id=pairing.item_ids[0],
            group_id=f"pairing:{feature.item_id}",
            rows=rows,
        )
    ]


def _pairing_who(state: _Built, feature: Feature, pairing: Pairing) -> str:
    """The words a pairing heading prints: a creator, or the day (§4)."""
    if pairing.heading_kind == "creator":
        facts = state.facts.get(feature.item_id)
        return facts.creator.name if facts is not None else ""
    return ""


def _shape(item: ItemFacts) -> str:
    """A notice's picture shape, which is how a run of notices is arranged (§7.4)."""
    aspect = item.picture.aspect if item.picture is not None else None
    if aspect is None:
        return "none"
    across, down = (int(side) for side in aspect.split(":"))
    return "wide" if down / across < 0.8 else "tall"


def _is_album(item: ItemFacts) -> bool:
    return bool(item.tracks)


def _tracks(item: ItemFacts) -> list[str]:
    """An album's tracks as the paper prints them: numbered, one to a row (§5)."""
    return [f"{number:02d} {track}" for number, track in enumerate(item.tracks, start=1)]


def _notice_block(style: Style, item: ItemFacts) -> str:
    """The style block that prints a notice of this kind (a section's head_blocks, §7.2)."""
    section = style.sections.get("album" if _is_album(item) else "notices")
    if section is None:
        raise FlowError("the style has no section that prints notices")
    # A kind the style names no notice for prints the plain notice: a title, a credit line
    # and its notes (page kit §5, "a notice with no picture prints the same parts without
    # one"). The style's notice blocks per kind are the furniture lane's data.
    name = section.head_blocks.get(item.kind) or section.head_block
    return name or "notice-video"


def _separator(style: Style) -> Item:
    """A rule between two features in the mixed stream (§7.2): 24, a rule, 24."""
    return gap(style.tokens.spacing_px[3])


def _notes(state: _Built, feature: Feature) -> list[Note]:
    """This feature's reasons, numbered through the edition in page order (§5)."""
    out: list[Note] = []
    for reason in feature.reasons:
        state.notes += 1
        text = state.style.reason_text.get(reason.code)
        sentence = text.says if text is not None else ""
        for name, value in reason.params.items():
            sentence = sentence.replace("{" + name + "}", str(value))
        control = (
            _label(state.style, f"setby.{text.control.lower()}", text.control)
            if text is not None
            else ""
        )
        out.append(Note(n=state.notes, item_id=feature.item_id, sentence=sentence, control=control))
    return out


def _label(style: Style, key: str, default: str) -> str:
    """A word from the style's label table, or the default when the style has none."""
    return style.labels.get(key, default)


def _length(style: Style, item: ItemFacts) -> str:
    """`16 min read`, in the paper's own words for the unit (page kit §4)."""
    if item.length is None:
        return ""
    words = style.labels.get(f"length.{item.length.unit}", "{n}")
    return words.replace("{n}", str(item.length.value))
