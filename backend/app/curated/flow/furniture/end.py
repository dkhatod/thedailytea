"""The end panel: the edition's last page, in the form the room allows (page kit §5, §7.6).

Three forms, chosen by the room under the last row: `band` (two columns), `stack` (its parts
one under another, spread over the height), `back` (the parts at the top and the paper's
name at the foot). The panel is composed of parts, not one block, because its "Coming up"
group is a run: nothing is printed when the edition has no item still to come, and each row
is the Coming up row's own block.

The numbers it prints are computed from the whole pool; the three computed lines are named
`numbers:<key>` so the critic can tell them apart.
"""

from __future__ import annotations

from collections.abc import Mapping, Sequence
from dataclasses import dataclass, replace

from app.curated.contracts.editorial import EditorialPlan, RundownMore
from app.curated.contracts.facts import ItemFacts
from app.curated.contracts.page_plan import Primitive
from app.curated.contracts.style import Frame, Style, TypeScale
from app.curated.typeset import Cut

from ..pieces import item_words, part_words
from .page import render, side_by_side, stack, written
from .words import NUMBER_KEYS, edition_words, fact, number_words


@dataclass(frozen=True)
class Panel:
    """The end panel as drawn: which form, its primitives, and how tall it came out."""

    form: str
    primitives: tuple[Primitive, ...]
    height_px: int


#: The mark a finished edition prints under its last row: the printer's "- 30 -".
#:
#: It is furniture, not content: no item owns it, and every edition in every style closes on
#: it (DK0411). The dash is the ASCII hyphen: the mark is a printer's sign, not prose.
END_MARK = "- 30 -"

#: The room the mark keeps above itself, so it never touches the panel's last row: three
#: body lines of air, the least the page kit gives two blocks that must read apart (§9).
END_MARK_GAP_PX = 36


def _mark(style: Style, frame: Frame, width: int, cuts: Mapping[str, Cut]) -> list:
    """The end mark, centred on the panel's measure (page kit §7.6).

    The line takes the paper's folio type (`foot`), which is the style's furniture line: a
    small, quiet label that names no item. Its two other slots are empty, so the block draws
    the mark alone, and its ink is centred in the measure the panel stands in: the primitive
    states no `center`, so the x is the middle less half the drawn line.
    """
    parts = render(
        style,
        "foot",
        {"paper.name": END_MARK, "page.n": "", "edition.label": ""},
        width,
        cuts,
        type_scale=frame.type_scale,
    )
    out: list = []
    for part in parts:
        if not part.lines:
            continue
        ink = max(line.width_px for line in part.lines)
        out.append(replace(part, x_px=max((width - ink) // 2, 0), w_px=ink))
    return out


def end_panel(
    style: Style,
    plan: EditorialPlan,
    facts: Mapping[str, ItemFacts],
    cuts: Mapping[str, Cut],
    frame: Frame,
    *,
    room_px: int,
    w_px: int | None = None,
) -> Panel:
    """The end panel in the form the room left allows (§7.6).

    A page with no room for even the band takes the panel on a page of its own, in the
    style's `own_page_form`; the caller asks for that form by passing that much room.
    """
    width = w_px if w_px is not None else frame.content_px
    words = {**edition_words(style, plan), **number_words(plan, facts)}
    form = _form(style, room_px)
    head = render(
        style,
        "end-panel-head-band" if form == "band" else "end-panel-head",
        words,
        width,
        cuts,
        type_scale=frame.type_scale,
    )
    numbers = render(style, "end-panel-numbers", words, width, cuts, type_scale=frame.type_scale)
    # The band's right column is half the content width: render it at the width it stands in,
    # or its parts are laid out 646 px wide and placed at x=414 (lane C's 340 px out). The
    # remainder lines stand in the left column, so they are rendered at that width too.
    column = (width - frame.gutter_px) // 2 if form == "band" else width
    more = _rundown_more(style, plan, column, cuts, frame, facts)
    coming = _coming(style, plan, facts, cuts, column, type_scale=frame.type_scale)
    if form == "band":
        half = (width - frame.gutter_px) // 2
        head = render(style, "end-panel-head-band", words, half, cuts, type_scale=frame.type_scale)
        narrow = render(style, "end-panel-numbers", words, half, cuts, type_scale=frame.type_scale)
        right = coming or narrow
        # The remainder lines stand in the band too: they are every item's way back into the
        # reader, and a form that dropped them lost a whole source's count (DK0401, round 6).
        left = stack([head, _glue(narrow, 18)]) if coming else head
        if more:
            left = stack([left, _glue(more, 12)])
        parts = side_by_side(left, right, half, frame.gutter_px)
    elif form == "back":
        parts = stack(
            [
                head,
                _glue(more, 24) if more else [],
                _glue(numbers, 48),
                _glue(coming, 48) if coming else [],
                _glue(
                    render(
                        style,
                        "end-panel-name",
                        words,
                        width,
                        cuts,
                        type_scale=frame.type_scale,
                    ),
                    48,
                ),
            ]
        )
    else:
        parts = stack(
            [
                head,
                _glue(more, 24) if more else [],
                _glue(numbers, 24),
                _glue(coming, 24) if coming else [],
            ]
        )
    # The mark closes the edition, whatever the form: every paper ends the way a finished
    # paper does, and the reader may read the last row to its full stop first (§7.6).
    parts = stack([parts, _glue(_mark(style, frame, width, cuts), END_MARK_GAP_PX)])
    owners = _owners(style, parts, plan, facts)
    for index, part in enumerate(parts):
        if part.lines and any(
            part.lines[0].text.startswith(f"{entry.source_name}, ") for entry in plan.rundown_more
        ):
            entry = next(
                one
                for one in plan.rundown_more
                if part.lines[0].text.startswith(f"{one.source_name}, ")
            )
            owners[index] = (None, f"rundown:more:{entry.source_id}")
            if index + 1 < len(owners):
                owners[index + 1] = (None, f"rundown:more:{entry.source_id}")
    primitives, _ = written(parts, frame, owners=owners)
    return Panel(form=form, primitives=tuple(primitives), height_px=_used(parts))


def _rundown_more(
    style: Style,
    plan: EditorialPlan,
    width: int,
    cuts: Mapping[str, Cut],
    frame: Frame,
    facts: Mapping[str, ItemFacts],
) -> list:
    """The items the rundown was too small to list, one line a source (plan §8.0).

    `BBC News, 24 more` in the rundown's own row style, after the rows and before the numbers:
    each line names the source it opens, so every item of a big day stays reachable.

    A paper that prints desks names each desk's remaining items inside that desk, so the panel
    prints none of them here: a reader must not read the same source's count twice.
    """
    if plan.desks:
        return []
    out: list = []
    for entry in plan.rundown_more:
        values = {"source.name": fact_name(entry, facts), "source.count": str(entry.count)}
        out.extend(render(style, "rundown-more", values, width, cuts, type_scale=frame.type_scale))
    return out


def fact_name(entry: RundownMore, facts: Mapping[str, ItemFacts]) -> str:
    """The outlet's own name when its facts state one, else the plan's label (plan §8.0)."""
    for item_id in entry.item_ids:
        item = facts.get(item_id)
        if item is not None and item.source_name:
            return item.source_name
    return entry.source_name


def _coming(
    style: Style,
    plan: EditorialPlan,
    facts: Mapping[str, ItemFacts],
    cuts: Mapping[str, Cut],
    width: int,
    *,
    type_scale: TypeScale | None = None,
) -> list:
    """`Coming up` and one row an item still to come; nothing at all when there is none."""
    if not plan.coming_up:
        return []
    blocks = [
        render(
            style,
            "end-panel-coming",
            edition_words(style, plan),
            width,
            cuts,
            type_scale=type_scale,
        )
    ]
    for item_id in plan.coming_up:
        item = fact(facts, item_id)
        blocks.append(
            render(
                style,
                "coming-up-row",
                item_words(style, item),
                width,
                cuts,
                item=item,
                type_scale=type_scale,
            )
        )
    parts = stack(blocks)
    # `Coming up` sits 6 px above its first row (edition.html `.ep .label{margin-bottom:6px}`).
    rows = [replace(part, y_px=part.y_px + 6) for part in parts[1:]]
    return [*parts[:1], *rows]


def _glue(parts: Sequence, gap_px: int) -> list:
    """One group of the panel, moved down by the space the form leaves above it."""
    return [replace(part, y_px=part.y_px + gap_px) for part in parts]


def _form(style: Style, room_px: int) -> str:
    """The form the room allows, in the style's own order of forms (§7.6)."""
    end = style.pages.end
    for form, least in (
        ("back", end.min_back_px),
        ("stack", end.min_stack_px),
        ("band", end.min_band_px),
    ):
        if form in end.forms and least is not None and room_px >= least:
            return form
    return "band" if "band" in end.forms else end.forms[0]


def _owners(
    style: Style, parts: Sequence, plan: EditorialPlan, facts: Mapping[str, ItemFacts]
) -> list[tuple[str | None, str | None]]:
    """Name what each part prints, so a critic can read the panel as the browser draws it.

    Two things are named: the three computed lines, `numbers:<key>`, and a Coming up row,
    which is the item it announces in the `ahead` group the plan's words give that list
    (page kit §5; `edition.html` carries the same id as `data-rundown-id`).
    """
    labels = [style.labels.get(f"numbers.{key}", key) for key in NUMBER_KEYS]
    rows = {
        facts[item_id].title: (item_id, "rundown:ahead")
        for item_id in plan.coming_up
        if item_id in facts
    }
    owners: list[tuple[str | None, str | None]] = [(None, None)] * len(parts)
    for index, part in enumerate(parts):
        if not part.lines:
            continue
        head = part_words(part)
        if head in rows:
            # A Coming up row is its title and the line under it; the rule between two
            # rows prints no item, so it keeps no owner.
            for offset in (0, 1):
                if index + offset < len(parts):
                    owners[index + offset] = rows[head]
            continue
        for key, label in zip(NUMBER_KEYS, labels, strict=True):
            if head.startswith(label):
                # The row is the label and the value that sits beside it: the critic reads
                # the group's words as one line, so both parts carry `numbers:<key>`.
                owners[index] = (None, f"numbers:{key}")
                if index + 1 < len(parts):
                    owners[index + 1] = (None, f"numbers:{key}")
    return owners


def _used(parts: Sequence) -> int:
    """How far the panel's parts reach down: its drawn height."""
    return max((part.y_px + part.height_px for part in parts), default=0)
