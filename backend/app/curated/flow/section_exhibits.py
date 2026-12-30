"""Stage suite exhibits within their owning sections."""

from __future__ import annotations

import re
from collections.abc import Sequence
from dataclasses import replace
from typing import Any

from app.curated.contracts.common import Reason
from app.curated.contracts.editorial import DeskPlan

from .desk_format import format_spec
from .exhibit import Exhibit, suite_exhibit
from .exhibit_guard import prints_as_feature as _prints_as_feature
from .furniture.head import inset
from .makeup_row import preview_grid
from .measure.block_layout import height_of
from .more_entries import _pool
from .printed import PrintedIds
from .section_types import Built, Section, make_section, record_drawn
from .suite_row import suite_head, suite_printed_ids


def stage_exhibits(state: Built) -> None:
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
        # A listing desk is a column of dated rows, not a plate: three of its items share an
        # aggregator, not a creator or a series, and a plate would set one event's own ticket
        # title as the page's headline (the 1 Dec paper's "Phoebe Bridgers Tickets").
        if format_spec(state.style, desk).group_by is not None:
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
        # The desk's line stays on the page where the desk's reading starts. The plate is a
        # head of its own: taking the opener moved the count three pages after the reader
        # opened News (F4, day-28 a4: p3 had no desk line, p6 had it).
        opener: tuple = ()
        gap = 0
        head = [
            *suite_head(
                state.style,
                state.cuts,
                exhibit,
                state.facts,
                state.frame_width,
                top_px=height_of(opener) + gap,
                desk_id=desk.desk_id,
                ledger=state.plan.ledger,
            ),
        ]
        # A suite is one composition, not a succession of stranded fragments. When its
        # measured head cannot fit the body box, leave the stories in their desk's flow.
        head_px, room_px = height_of(head), _page_room(state)
        if head_px > room_px:
            state.sections.insert(
                indices[0],
                Section(
                    name=desk.format,
                    section_id=desk.format,
                    items=(),
                    desk_id=desk.desk_id,
                    finding=Reason(
                        kind="layout",
                        code="layout.exhibit_does_not_fit",
                        params={"desk": desk.desk_id, "head_px": head_px, "room_px": room_px},
                    ),
                ),
            )
            continue
        # A suite's stories leave early; the next few stories print once in one clean
        # preview grid instead of a hole at the foot (the owner's cut-truth ruling).
        preview = state.style.body_cut.preview
        preview_ids: list[str] = []
        grid: Any = None
        if state.frame_id == "a4" and state.frame_id in preview.frames:
            # A preview never takes a story the paper already prints: the lead's body was
            # replaced by three cells of its own title, which is how a4 lost every main.
            #
            # **This desk's own sections are not "already printed"**: the plate takes its
            # stories out of them a few lines below (`_without`), so asking them first answered
            # "printed" for every item and the foot never got its grid (the art paper's p5, 45 %
            # air, edition 21). A story another desk prints is a different question, and that is
            # the one this asks.
            printed = PrintedIds.of_sections(
                [section for section in state.sections if section.desk_id != desk.desk_id],
                state.plan,
            )
            pool = [
                item_id
                for item_id in _desk_order(state, desk)
                if item_id not in exhibit.item_ids
                and item_id in state.facts
                and not printed.includes(item_id)
            ]
            preview_ids = pool[: preview.columns * preview.rows]
            # **The grid asks the room**: a foot with two rows of room takes two rows of
            # stories, not the one row the style's floor states. Each candidate is measured at
            # the foot's own height, so the page closes on a grid that fits rather than on the
            # air a fixed row count left.
            top = height_of(head) + state.style.tokens.spacing_px[3]
            room = _page_room(state) - top - state.style.tokens.spacing_px[2]
            best: tuple[list[str], Any, int] | None = None
            for rows in range(preview.rows, preview.rows + 2):
                ids = pool[: preview.columns * rows]
                if not ids:
                    break
                candidate = preview_grid(
                    state.style,
                    state.cuts,
                    state.facts,
                    ids,
                    [state.frame_width],
                    grid=preview.model_copy(update={"rows": rows}),
                    principal=exhibit.item_ids[0],
                    type_scale=state.type_scale,
                )
                if candidate.height_px <= room:
                    best = (ids, candidate, rows)
                    continue
                break
            if best is not None:
                preview_ids, grid, chosen_rows = best
        spare_ids: set[str] = set()
        if preview_ids and grid is not None:
            # The grid closes the foot only when it fits the page's own box: a head that
            # already reaches the foot leaves the stories to the desk flow, which pours
            # them on the next page (no ink past the folio, A1's own boundary).
            top = height_of(head) + state.style.tokens.spacing_px[3]
            limit = _page_room(state) - state.style.tokens.spacing_px[2]
            frame = next(
                one for one in state.style.frames if one.frame_id == state.frame_id
            )
            body_room = (
                frame.height_px - frame.margin_top_px - frame.margin_bottom_px
            )
            available = body_room - top
            if available > 0 and top + grid.height_px <= limit:
                filled = preview_grid(
                    state.style,
                    state.cuts,
                    state.facts,
                    preview_ids,
                    [state.frame_width],
                    grid=preview.model_copy(update={"rows": chosen_rows}),
                    principal=exhibit.item_ids[0],
                    type_scale=state.type_scale,
                    fill_px=available,
                )
                over = top + filled.height_px - limit
                if over > 0:
                    filled = preview_grid(
                        state.style,
                        state.cuts,
                        state.facts,
                        preview_ids,
                        [state.frame_width],
                        grid=preview.model_copy(update={"rows": chosen_rows}),
                        principal=exhibit.item_ids[0],
                        type_scale=state.type_scale,
                        fill_px=available - over,
                    )
                if top + filled.height_px <= limit:
                    grid = filled
                head.extend(replace(part, y_px=part.y_px + top) for part in grid.parts)
                spare_ids = set(preview_ids)
            else:
                spare_ids = set()
        record_drawn(state, head)
        # Only the stories the plate's cells can hold leave the desk: a suite the measure
        # refuses to print whole keeps the extra stories in the desk's own sections, where they
        # print at a readable measure (`flow.suite_row._cells` negotiates the count).
        spare = (
            set(suite_printed_ids(state.style, state.cuts, exhibit, state.facts, state.frame_width))
            | spare_ids
        )
        saved = state.desk_id
        state.desk_id = desk.desk_id
        built: list[Section] = []
        for index, section in enumerate(state.sections):
            if index == indices[0]:
                built.append(
                    make_section(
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
        _fill_short_briefing(state, desk, spare)
    _renumber(state)


#: A numbered row's number: two digits, the program's own mark.
_ROW_NUMBER = re.compile(r"^\d{2}$")


def _renumber(state: Built) -> None:
    """A desk's numbered rows count on from one another, so no number is skipped.

    The plate takes items out of a desk's pages, and a number the desk states by rank then
    skips the ones the plate carries (the 1 Dec YouTube page printed 02,03,04 and then
    05,07,09). A desk whose numbers already run on is left exactly as it printed them; a desk
    whose numbers skip is renumbered from the first number it printed, in print order.
    """
    for desk in state.plan.desks:
        places: list[tuple[int, int, int, int]] = []
        for index, section in enumerate(state.sections):
            if section.desk_id != desk.desk_id:
                continue
            for item_index, item in enumerate(section.items):
                for part_index, part in enumerate(item.parts):
                    lines = tuple(part.lines or ())
                    if part.type != "text" or len(lines) != 1:
                        continue
                    text = lines[0].text.strip()
                    if _ROW_NUMBER.match(text):
                        places.append((index, item_index, part_index, int(text)))
        if len(places) < 2:
            continue
        stated = [one[3] for one in places]
        if stated == list(range(stated[0], stated[0] + len(stated))):
            continue
        for number, (section_index, item_index, part_index, _was) in enumerate(places, stated[0]):
            section = state.sections[section_index]
            items = list(section.items)
            item = items[item_index]
            parts = list(item.parts)
            line = parts[part_index].lines[0]
            parts[part_index] = replace(
                parts[part_index],
                lines=(line.model_copy(update={"text": f"{number:02d}"}),),
            )
            items[item_index] = replace(item, parts=tuple(parts))
            state.sections[section_index] = replace(section, items=tuple(items))


def _page_room(state: Built) -> int:
    """The room a section head may use on its page: the frame's own box for a body page.

    `PageBox.bottom_px` is the foot's **coordinate**, not its inset, so the room is
    `bottom - top`. The first version subtracted both from the frame's height and returned the
    inset's own depth — 48 px — so every preview grid was refused as "would not fit" and every
    short page kept its air (the art paper's p5, 45 %, edition 21).
    """
    frame = next(one for one in state.style.frames if one.frame_id == state.frame_id)
    box = inset(state.style, frame, "body")
    return max(box.bottom_px - box.top_px, 0)


def _fill_short_briefing(state: Built, desk: DeskPlan, used: set[str]) -> None:
    """Give a short briefing section one clean preview grid, not a third of a page of air.

    The candidates are the desk's own items that no section prints; the grid prints each
    once, and `collect_more` then leaves them out of the back page. A grid that would not
    fit the page is not added: no overflow for the sake of filling space.
    """
    preview = state.style.body_cut.preview
    if desk.format != "briefing" or state.frame_id != "a4":
        return
    if state.frame_id not in preview.frames:
        return
    indices = [
        index for index, section in enumerate(state.sections) if section.desk_id == desk.desk_id
    ]
    if not indices:
        return
    printed = {part.item_id for section in state.sections for part in section.head if part.item_id}
    printed.update(
        item.item_id for section in state.sections for item in section.items if item.item_id
    )
    printed.update(
        item_id
        for section in state.sections
        if section.pages is not None and hasattr(section.pages, "ids")
        for item_id in section.pages.ids
    )
    # Pairing lines and features are placed by the pour, after this pass; they are
    # printed stories all the same and must not reappear in a desk's preview grid.
    printed.update(item_id for pair in state.plan.pairings for item_id in pair.item_ids)
    printed.update(feature.item_id for feature in state.plan.features)
    owned = set(desk.item_ids)
    candidates = [
        item_id
        for item_id in _pool(state.plan)
        if item_id in owned
        and item_id in state.facts
        and item_id not in used
        and item_id not in printed
    ][: preview.columns * preview.rows]
    if not candidates:
        return
    grid = preview_grid(
        state.style,
        state.cuts,
        state.facts,
        candidates,
        [state.frame_width],
        grid=preview,
        principal=desk.desk_id,
        type_scale=state.type_scale,
    )
    last = state.sections[indices[-1]]
    used_px = height_of(list(last.head)) + sum(item.height_px for item in last.items)
    if used_px + grid.height_px > _page_room(state):
        return
    head = [*last.head, *grid.parts]
    record_drawn(state, grid.parts)
    # The grid's stories now belong to this page: every other section, including a
    # composed desk's filler, must let them go or the paper prints them twice.
    state.sections[:] = [_without(section, set(candidates)) for section in state.sections]
    state.sections[indices[-1]] = replace(state.sections[indices[-1]], head=tuple(head))


def _desk_order(state: Built, desk: DeskPlan) -> list[str]:
    """Every item the desk owns, in the plan's reading order, once each."""
    owned = set(desk.item_ids)
    # A set's iteration order is a process secret: it reordered a desk's pictured suite
    # between hash seeds. The desk's own list is its reading order, so append that.
    order = [*state.plan.order, *desk.item_ids]
    seen: set[str] = set()
    out: list[str] = []
    for item_id in order:
        if item_id in owned and item_id not in seen and item_id in state.facts:
            seen.add(item_id)
            out.append(item_id)
    return out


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
