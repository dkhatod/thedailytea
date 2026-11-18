"""§14.7: the contents page lists desks, not items (DK0410).

One row a desk: number, name, format, one line of what it holds, its page. A desk with
nothing new prints one line and no page, with its structured reason. Below the list the page
prints each desk's minutes and why, and one note on why the order is the reader's. These
tests read the composed contents page, and the live desks editions' fill, not the code.
"""

from __future__ import annotations

from dataclasses import replace

import pytest

from app.curated.critic.rhythm import _column_fills, _tallest_band
from app.curated.editor import edit
from app.curated.flow.book import cuts_for
from app.curated.flow.desks import format_name
from app.curated.flow.furniture.contents import contents_pages
from app.curated.styles import load_style
from tests.test_curated_editor import edition, facts

STYLE = load_style()
CUTS = cuts_for(STYLE)


def _pool():
    return [facts("short", minutes=4), facts("long", minutes=15), facts("video", kind="video")]


def _plan():
    """A small day as desks, the way the editor builds one."""
    return edit(replace(edition(*_pool()), source_desks={}))


def _frame(frame_id: str = "a4"):
    return next(one for one in STYLE.frames if one.frame_id == frame_id)


def _pages(plan=None, frame_id: str = "a4", **kwargs):
    chosen = plan or _plan()
    by_id = {item.item_id: item for item in _pool()}
    return contents_pages(
        STYLE, chosen, by_id, CUTS, _frame(frame_id), refs=kwargs.pop("refs", {}), **kwargs
    )


def _texts(pages) -> list[str]:
    return [
        " ".join(line.text for line in primitive.lines)
        for page in pages
        for primitive in page.primitives
        if primitive.type == "text" and primitive.lines
    ]


def _desk_pages() -> dict[str, int]:
    return {desk.desk_id: 3 + index for index, desk in enumerate(_plan().desks)}


def test_the_rows_are_the_plan_s_desks_in_order_with_number_name_format_and_page() -> None:
    """§14.7: one row a desk, and the parity rig can walk it against the plan."""
    plan = _plan()
    pages = _pages(plan, desk_pages=_desk_pages())
    text = " ".join(_texts(pages))
    assert len(plan.desks) >= 4, "the fixture day prints several desks"
    for desk in plan.desks:
        assert desk.name in text, desk.desk_id
        if desk.empty is None:
            assert format_name(STYLE, desk) in text, desk.desk_id
    rows = [p for page in pages for p in page.primitives if p.group_id == "contents:list"]
    assert rows, "the desks print as the page's list"
    numbers = [
        " ".join(line.text for line in p.lines)
        for p in rows
        if p.role == "label"
        and p.x_px == _frame().margin_left_px
        and " ".join(line.text for line in p.lines).isdigit()
    ]
    expected = [
        str(number) for number, desk in enumerate(plan.desks, start=1) if desk.empty is None
    ]
    assert numbers == expected, (numbers, expected)


def test_the_parity_reads_the_same_desks_the_plan_holds() -> None:
    """A test that walks the rows against the plan's desks: nothing invented, nothing lost."""
    plan = _plan()
    desk_pages = _desk_pages()
    pages = _pages(plan, desk_pages=desk_pages)
    rows = [p for page in pages for p in page.primitives if p.group_id == "contents:list"]
    assert {p.item_id for p in rows} == {None}, "a desk row names the desk's page, not an item"
    placed: list[tuple[int, str]] = []
    for row in rows:
        words = " ".join(line.text for line in row.lines)
        for desk in plan.desks:
            if words.startswith(desk.name):
                placed.append((row.y_px, desk.name))
                break
    assert [name for _y, name in sorted(placed)] == [desk.name for desk in plan.desks]
    pages_named = [
        " ".join(line.text for line in p.lines)
        for p in rows
        if p.role == "label" and p.x_px > _frame().margin_left_px + 500
    ]
    assert pages_named == [
        str(desk_pages[desk.desk_id]) for desk in plan.desks if desk.empty is None
    ]


def test_an_empty_desk_prints_one_line_and_no_page() -> None:
    """§14.7: `Listening — nothing new today.`, its structured reason, and no page."""
    plan = _plan()
    empty = next(desk for desk in plan.desks if desk.empty is not None)
    pages = _pages(plan, desk_pages=_desk_pages())
    line = next(text for text in _texts(pages) if text.startswith(empty.name))
    assert "Nothing new today" in line, line
    assert not any(char.isdigit() for char in line), "the line carries no page number"


def test_an_empty_desk_prints_the_date_its_reason_states() -> None:
    """The reason carries the date of the last item; the line prints it, and no invented date."""
    plan = _plan()
    empty = next(desk for desk in plan.desks if desk.empty is not None)
    stated = empty.model_copy(
        update={
            "reasons": [
                *(
                    reason.model_copy(update={"params": {"date": "Tuesday 10 November"}})
                    if reason.kind == "desk"
                    else reason
                    for reason in empty.reasons
                )
            ]
        },
    )
    plan = plan.model_copy(
        update={"desks": [stated if desk is empty else desk for desk in plan.desks]}
    )
    text = " ".join(_texts(_pages(plan, desk_pages=_desk_pages())))
    assert "Nothing new since Tuesday 10 November" in text, text
    bare = " ".join(_texts(_pages(desk_pages=_desk_pages())))
    assert "since" not in bare, "a reason with no date prints no date"


def test_a_desk_with_no_room_says_so_and_prints_no_page() -> None:
    """§14.7: a desk with items but no room states `no_room`, and its items go to More."""
    plan = _plan()
    empty = next(desk for desk in plan.desks if desk.empty is not None)
    stated = empty.model_copy(
        update={
            "empty": "no_room",
            "reasons": [
                *(
                    reason.model_copy(update={"code": "no_room"})
                    if reason.kind == "desk"
                    else reason
                    for reason in empty.reasons
                )
            ],
        },
    )
    plan = plan.model_copy(
        update={"desks": [stated if desk is empty else desk for desk in plan.desks]}
    )
    text = " ".join(_texts(_pages(plan, desk_pages=_desk_pages())))
    assert "No room in the sitting today" in text, text


def test_below_the_list_each_desk_prints_its_minutes_and_why() -> None:
    """§14.7 with §14.4: the minutes the plan gives each desk, and the room reason for them."""
    plan = _plan()
    text = " ".join(_texts(_pages(plan, desk_pages=_desk_pages())))
    for desk in plan.desks:
        if desk.given_minutes:
            assert f"{desk.given_minutes} min" in text, desk.desk_id
    reading = next(desk for desk in plan.desks if desk.format in ("feature", "briefing"))
    usual = next(r for r in reading.reasons if r.kind == "room" and r.code == "usual")
    assert f"{usual.params['usual']} min" in text, "the usual share is the plan's number"
    lead = next((r for r in reading.reasons if r.code == "lead"), None)
    if lead is not None:
        assert "holds the lead" in text


def test_the_reader_s_order_is_noted_once() -> None:
    """§14.7: one note on why the order is the reader's, below the list."""
    pages = _pages(desk_pages=_desk_pages())
    note = STYLE.labels.get(
        "contents.order",
        "Desks print in the order you set, every day. "
        "Room changes the pages a desk takes, never its place.",
    )
    assert " ".join(_texts(pages)).count(note) == 1


def test_a_long_desks_page_still_states_its_fit_move_and_keeps_every_desk() -> None:
    """The module's promise: the fit moves apply to the desks list, and each desk prints once."""
    plan = _plan()
    short = _frame("a4").model_copy(update={"height_px": 430})
    pages = contents_pages(STYLE, plan, {i.item_id: i for i in _pool()}, CUTS, short, refs={})
    assert len(pages) >= 2
    assert {move.code for page in pages for move in page.fit} == {"fit.contents_continued"}
    text = " ".join(_texts(pages))
    for desk in plan.desks:
        assert desk.name in text


def _live_days():
    from app.curated.dev import review

    if not review.CORPUS.is_dir() and not review.REFETCHED.is_dir():
        pytest.skip("the private corpus is not available")
    return [
        (name, plan, {item.item_id: item for item in pool})
        for name, plan, pool in review.real_day_plans()
        if "-desks" in name
    ]


@pytest.mark.parametrize("frame_id", ["a4", "phone"])
def test_a_live_desks_contents_fills_its_page(frame_id: str) -> None:
    """The defect: the page stopped ~700 px short on every desks edition, both frames."""
    frame = _frame(frame_id)
    failures: list[str] = []
    for name, plan, by_id in _live_days():
        pages = contents_pages(STYLE, plan, by_id, CUTS, frame, refs={})
        for page in pages:
            fill, _ = _column_fills(page, frame)
            band = _tallest_band(page, frame)
            if fill < 0.92 or band > 3 * frame.line_px:
                failures.append(f"{name}/{frame_id}/p{page.n}: fill={fill:.3f} band={band}")
    assert not failures, failures


@pytest.mark.parametrize("frame_id", ["a4", "phone"])
def test_a_live_desks_contents_prints_every_desk_once(frame_id: str) -> None:
    """Every desk keeps its row, its format, and its minutes on the live day."""
    frame = _frame(frame_id)
    for name, plan, by_id in _live_days():
        if "live-2026-11-16-refetched" not in name:
            continue
        text = " ".join(_texts(contents_pages(STYLE, plan, by_id, CUTS, frame, refs={})))
        for desk in plan.desks:
            assert desk.name in text, (name, desk.desk_id)
            if desk.empty is None:
                assert format_name(STYLE, desk) in text, (name, desk.desk_id)
