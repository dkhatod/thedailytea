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

from app.curated.contracts.editorial import EditorialPlan
from app.curated.contracts.facts import ItemFacts
from app.curated.contracts.page_plan import Primitive
from app.curated.contracts.style import Frame, Style
from app.curated.typeset import Cut

from ..pieces import item_words
from .page import render, side_by_side, stack, written
from .words import NUMBER_KEYS, edition_words, fact, number_words


@dataclass(frozen=True)
class Panel:
    """The end panel as drawn: which form, its primitives, and how tall it came out."""

    form: str
    primitives: tuple[Primitive, ...]
    height_px: int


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
        style, "end-panel-head-band" if form == "band" else "end-panel-head", words, width, cuts
    )
    numbers = render(style, "end-panel-numbers", words, width, cuts)
    # The band's right column is half the content width: render it at the width it stands in,
    # or its parts are laid out 646 px wide and placed at x=414 (lane C's 340 px out).
    column = (width - frame.gutter_px) // 2 if form == "band" else width
    coming = _coming(style, plan, facts, cuts, column)
    if form == "band":
        half = (width - frame.gutter_px) // 2
        head = render(style, "end-panel-head-band", words, half, cuts)
        narrow = render(style, "end-panel-numbers", words, half, cuts)
        right = coming or narrow
        left = stack([head, _glue(narrow, 18)]) if coming else head
        parts = side_by_side(left, right, half, frame.gutter_px)
    elif form == "back":
        parts = stack(
            [
                head,
                _glue(numbers, 48),
                _glue(coming, 48) if coming else [],
                _glue(render(style, "end-panel-name", words, width, cuts), 48),
            ]
        )
    else:
        parts = stack(
            [
                head,
                _glue(numbers, 24),
                _glue(coming, 24) if coming else [],
            ]
        )
    primitives, _ = written(parts, frame, owners=_owners(style, parts, plan, facts))
    return Panel(form=form, primitives=tuple(primitives), height_px=_used(parts))


def _coming(
    style: Style,
    plan: EditorialPlan,
    facts: Mapping[str, ItemFacts],
    cuts: Mapping[str, Cut],
    width: int,
) -> list:
    """`Coming up` and one row an item still to come; nothing at all when there is none."""
    if not plan.coming_up:
        return []
    blocks = [render(style, "end-panel-coming", edition_words(style, plan), width, cuts)]
    for item_id in plan.coming_up:
        item = fact(facts, item_id)
        blocks.append(
            render(style, "coming-up-row", item_words(style, item), width, cuts, item=item)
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
        head = part.lines[0].text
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
