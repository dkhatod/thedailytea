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

from app.curated.contracts.common import Reason
from app.curated.contracts.editorial import EditorialPlan, Feature
from app.curated.contracts.facts import ItemFacts, Picture
from app.curated.contracts.style import Style, TypeScale
from app.curated.typeset import Cut

from .blocks import Part
from .columns import Item
from .desk_words import head_name, lede
from .errors import FlowError
from .feature_sections import _label, _ordered, _pairing_items, _stream_of, _values, main_ending
from .furniture.breather import arc
from .leadhead import Note
from .notices import Notices, NoticeSection
from .pieces import (
    block_item,
    column_rule,
    gap,
    short_entry_block,
)
from .returned import with_returned
from .section_exhibits import stage_exhibits
from .section_types import (
    SECTION_LEAD,
    SECTION_MIXED,
    SECTION_RUNDOWN,
    Built,
    SectionGroup,
    Sections,
    make_section,
)

#: The name a dropped section's finding carrier takes: never a desk, never a format.
SECTION_DROPPED = "dropped"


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
) -> Sections:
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
        kept = [
            section
            for section in state.sections
            if section.items
            or section.pages is not None
            or any(part.item_id for part in section.head)
        ]
        # A section the paper drops says so: a desk's page whose shape prints nothing (a
        # procedure that measured no material, a page built from parts the pour could not
        # take) must not vanish silently. The next desk reads the reason, not a screenshot.
        dropped = len(state.sections) - len(kept)
        if dropped:
            state.sections[:] = kept
            state.sections.append(
                make_section(
                    state,
                    name=SECTION_DROPPED,
                    section_id=SECTION_DROPPED,
                    items=(),
                    width_px=state.frame_width,
                    finding=Reason(
                        kind="layout",
                        code="flow.section_dropped",
                        params={"count": dropped, "reason": "no items, no pages, no item head"},
                    ),
                )
            )
            kept.append(state.sections[-1])
        state.sections[:] = kept
        return Sections(arc(state), [*state.pairing_returns, *state.read_demoted])
    if plan.kind == "rundown":
        # A rundown edition prints no lead and no feature: cover, then the day's rows (§8.0).
        _rundown(state)
        return Sections(arc(state), state.pairing_returns)
    print_features(state, _ordered(plan))
    _flush_notices(state)
    _rundown(state)
    return Sections(arc(state), state.pairing_returns)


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
    main_ending(state, feature, item)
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


def _separator(style: Style) -> Item:
    """A rule between two features in the mixed stream (§7.2): 24, a rule, 24."""
    return gap(style.tokens.spacing_px[3])
