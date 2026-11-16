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

from collections.abc import Callable, Mapping, Sequence
from dataclasses import dataclass, field, replace

from app.curated.contracts.editorial import EditorialPlan, Feature, Pairing
from app.curated.contracts.facts import ItemFacts
from app.curated.contracts.style import SectionDef, Style
from app.curated.typeset import Cut

from .blocks import BlockContext, Part, render
from .columns import Item
from .errors import FlowError
from .furniture.words import previously_words
from .leadhead import Note, head_parts, lead_head, note_item, rail_beside
from .pieces import block_item, body_items, box_of, column_rule, gap, item_words, length_label

#: What a feature prints as. The style's section rules decide; these are the cases.
SECTION_LEAD = "lead"
SECTION_ARTICLE = "article"
SECTION_MIXED = "mixed"
SECTION_RUNDOWN = "rundown"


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
    groups: tuple[SectionGroup, ...] = ()
    head_of: Callable[[int], tuple[Part, ...]] | None = None
    feature_groups: Mapping[str, str] = field(default_factory=dict)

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
    run: list[tuple[Feature, ItemFacts, list[Note]]] = field(default_factory=list)


def build(
    style: Style,
    plan: EditorialPlan,
    facts: Mapping[str, ItemFacts],
    cuts: Mapping[str, Cut],
    *,
    frame_width: int,
    column_width: int,
    gutter_px: int = 0,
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
        gutter_px=gutter_px,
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
    """The lead: its head across the columns, then its body poured after it.

    The head prints the lead's picture with its notes beside it (page kit §5, "beside the
    picture"): `flow.js`'s `.lead-row` puts the rail in what the picture leaves, 34 px away.
    A lead whose picture leaves no room for a rail (the phone frame) keeps its notes in the
    stream, under the picture, which is where they printed before the rail existed.
    """
    style = state.style
    section = _lede(style, SECTION_LEAD)
    head, railed = lead_head(
        style,
        state.cuts,
        item,
        notes,
        block_name=section.head_block,
        values=_values(state, item),
        width_px=state.frame_width,
        gutter_px=state.gutter_px,
        scale=state.scale,
    )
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
        Section(
            name=SECTION_LEAD,
            section_id=SECTION_LEAD,
            items=tuple(items),
            head=tuple(head),
            features=(item.item_id,),
            label=length_label(style, item),
            starts_page=section.starts_page,
            stock=section.starts_page,
            stream=section.stream,
        )
    )


def _article(state: _Built, feature: Feature, item: ItemFacts, notes: Sequence[Note]) -> None:
    """A full article long enough to take a spanning head (page kit §7.2)."""
    style = state.style
    section = _lede(style, SECTION_ARTICLE)
    head = head_parts(
        state.style,
        state.cuts,
        section.head_block,
        item,
        width_px=state.frame_width,
        feature=feature,
        scale=state.scale,
        values=_values(state, item),
    )
    items = _stream_of(state, feature, item, notes, card=section.card_block)
    state.sections.append(
        Section(
            name=SECTION_ARTICLE,
            section_id=SECTION_ARTICLE,
            items=tuple(items),
            head=tuple(head),
            features=(item.item_id,),
            label=length_label(style, item),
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
        BlockContext(values=_values(state, item), item=item, scale=state.scale),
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
    """One notice across both columns: its picture large in the left, its words in the right.

    `flow.js`'s `wideHead`: this is the section's **head**, not a column item, so the page
    prints it across the content width and the pour may grow its picture into the room the
    page leaves (§7.5 step 2). Its notes and pairing line follow as column items.
    """
    feature, item, notes = entry
    parts = render(
        state.style,
        _notice_block(state.style, item),
        BlockContext(
            values={
                **_values(state, item),
                **previously_words(state.style, item, feature.reasons),
            },
            item=item,
            rows=_tracks(item),
            scale=state.scale,
        ),
        state.frame_width,
        state.cuts,
    )
    if not parts:
        raise FlowError(f"the notice for `{item.item_id}` rendered nothing")
    group_id = f"notice:{item.item_id}"
    named = tuple(replace(part, item_id=item.item_id, group_id=group_id) for part in parts)
    placed, railed = rail_beside(
        state.style,
        state.cuts,
        named,
        notes,
        width_px=state.frame_width,
        gutter_px=state.gutter_px,
    )
    items = (*([] if railed else _note_items(state, notes)), *_pairing_items(state, feature))
    state.sections.append(
        Section(
            name="album" if album else "notices",
            section_id="album" if album else "notices",
            items=tuple(items),
            head=tuple(placed),
            features=(item.item_id,),
            label=length_label(state.style, item),
        )
    )


def _notice_pair(state: _Built, pair: Sequence[tuple[Feature, ItemFacts, list[Note]]]) -> None:
    """Two notices of one shape side by side, tops level (§7.2, §7.4)."""
    items: list[Item] = []
    for feature, item, notes in pair:
        head = block_item(
            state.style,
            _notice_cell_block(state.style, item),
            {
                **_values(state, item),
                **previously_words(state.style, item, feature.reasons),
            },
            state.column_width,
            state.cuts,
            item=item,
            item_id=item.item_id,
            group_id=f"notice:{item.item_id}",
            rows=_tracks(item),
            scale=state.scale,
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
    """Every item that is not a feature and not a pairing line (§7.3, "The rundown").

    The rundown is built as groups, not as one list of items: a page that falls short starts
    the rows of its own group before the rundown is reached (§7.4 step 6), so the rows left
    and the counts its heads print are only known when the pour gets here.
    """
    style = state.style
    groups: list[SectionGroup] = []
    feature_groups: dict[str, str] = {}
    for group in state.plan.rundown:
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
                rows=tuple(_rundown_row(state, item_id, group.group_id) for item_id in ids),
                head=_group_head(state, group.group_id, label),
            )
        )
    if not groups:
        return
    total = sum(len(group.rows) for group in groups)
    state.sections.append(
        Section(
            name=SECTION_RUNDOWN,
            section_id=SECTION_RUNDOWN,
            items=(),
            groups=tuple(groups),
            head_of=_rundown_head(state),
            feature_groups=feature_groups,
            label=_label(style, "rundown.more", str(total)).replace("{n}", str(total)),
        )
    )


def _rundown_row(state: _Built, item_id: str, group_id: str) -> Item:
    """One row of the rundown: its title, who it is by, and how long it takes."""
    return block_item(
        state.style,
        "rundown-row",
        _values(state, state.facts[item_id]),
        state.column_width,
        state.cuts,
        item=state.facts[item_id],
        item_id=item_id,
        group_id=f"rundown:{group_id}",
    )


def _group_head(state: _Built, group_id: str, label: str) -> Callable[[int], Item]:
    """The group's name and the number of its rows still to print, for that many rows."""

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
            state.column_width,
            state.cuts,
            group_id=f"rundown:{group_id}",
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


#: The style block that prints a pairing, by how many lines it carries (flow.js caps at three).
PAIRING_BLOCKS = {1: "pairing", 2: "pairing-two", 3: "pairing-three"}


def _pairing_items(state: _Built, feature: Feature) -> list[Item]:
    """The pairing line that follows a feature, when the editor made one (§5 pairing).

    A paired item leaves the rundown, so the editor's pairing is recorded here as well as
    printed: the same list decides what the back of the paper holds.
    """
    pairing = next((p for p in state.plan.pairings if p.feature_id == feature.item_id), None)
    if pairing is None:
        return []
    rows = [facts for item_id in pairing.item_ids if (facts := state.facts.get(item_id))]
    if not rows:
        return []
    for item_id in pairing.item_ids:
        state.paired.add(item_id)
    block = PAIRING_BLOCKS.get(len(rows))
    if block is None:
        raise FlowError(f"a pairing carries {len(rows)} lines: the style prints up to three")
    item = block_item(
        state.style,
        block,
        _pairing_values(state, feature, pairing, rows),
        state.column_width,
        state.cuts,
        item_id=pairing.item_ids[0],
        group_id=f"pairing:{feature.item_id}",
    )
    return [replace(item, parts=_row_ids(item.parts, rows))]


def _row_ids(parts: Sequence[Part], rows: Sequence[ItemFacts]) -> tuple[Part, ...]:
    """Name each row a pairing prints with the paired item it is.

    `flow.js` stamps every pairing row with its own `data-pairing-id`, so a reader can open
    the paired item; our block prints one row per paired item, whose words are that item's
    title. A part that prints no row keeps no id (the heading names none).
    """
    remaining = {facts.title: facts.item_id for facts in rows}
    out: list[Part] = []
    for part in parts:
        title = part.lines[0].text if part.lines else ""
        if title in remaining:
            out.append(replace(part, line_ids=(remaining.pop(title),)))
        else:
            out.append(part)
    return tuple(out)


def _pairing_values(
    state: _Built, feature: Feature, pairing: Pairing, rows: Sequence[ItemFacts]
) -> dict[str, str]:
    """The slots a pairing block names: its heading, then each line's title, kind and length."""
    style = state.style
    label = style.labels.get(f"pairing.{pairing.heading_kind}", "{creator}")
    values = {"pairing.heading": label.replace("{creator}", _pairing_creator(state, feature))}
    for index, facts in enumerate(rows):
        values[f"pairing.{index}.title"] = facts.title
        values[f"pairing.{index}.kind"] = facts.kind
        values[f"pairing.{index}.length"] = length_label(style, facts)
    return values


def _pairing_creator(state: _Built, feature: Feature) -> str:
    """The creator a pairing heading names: the feature's own (§5, "Also from ...")."""
    facts = state.facts.get(feature.item_id)
    return facts.creator.name if facts is not None else ""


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


def _notice_cell_block(style: Style, item: ItemFacts) -> str:
    """The block a pair cell prints: the kind's own cell when the style has one.

    A feature notice spans the content width and draws its picture beside its words
    (`flow.js`'s `wideHead`); a pair cell is half that width, where the same row would leave
    the words too narrow and the picture too wide. `flow.js`'s `card` draws a cell: wide art
    above the title, tall art beside it. The style names the cell block `<head>-cell`; a
    style written before cells existed falls back to the head block.
    """
    head = _notice_block(style, item)
    cell = f"{head}-cell"
    return cell if cell in style.blocks else head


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
