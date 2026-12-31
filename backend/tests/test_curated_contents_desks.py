"""§14.7: the contents indexes the active day and ends with air (DK0410, DK0414).

One row a desk that has material: number, name, format, one line of what it holds, its page.
A desk that is empty prints no row; the quiet desks share one discreet furniture line built
from their `desk/empty/no_new_items` reasons. Below the list the page prints each active
desk's minutes and why, and one note on why the order is the reader's. The page ends with an
intentional foot margin, so the last line never sits inside it. These tests read the composed
page, not the code.
"""

from __future__ import annotations

from dataclasses import replace

import pytest

from app.curated.contracts.editorial import LedgerNumber, format_minutes
from app.curated.flow import desk_format as desk_flow
from app.curated.flow.book import cuts_for
from app.curated.flow.desk_format import format_name
from app.curated.flow.furniture.contents import FOOT_AIR_PX, contents_pages
from app.curated.flow.furniture.head import inset
from app.curated.styles import load_style
from tests.curated_editor_fixtures import edit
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
    muted = {row.id for row in STYLE.desks if row.mute_when_quiet}
    for desk in plan.desks:
        if desk.empty is not None and desk.desk_id in muted:
            continue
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
    # Rebaselined (DK0454): ADR-0088 amendment 10 §8 says "the contents number only the
    # desks that print". A quiet desk keeps no row, so it keeps no number and the printed
    # numbers run 1..N. The old expectation numbered the plan's desks and printed 1, 3, 5;
    # the reader who sees a gap asks where 2 went.
    printed = [desk for desk in plan.desks if desk.empty is None]
    expected = [str(number) for number in range(1, len(printed) + 1)]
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
    assert [name for _y, name in sorted(placed)] == [
        desk.name for desk in plan.desks if desk.empty is None
    ]
    pages_named = [
        " ".join(line.text for line in p.lines)
        for p in rows
        if p.role == "label" and p.x_px > _frame().margin_left_px + 500
    ]
    assert pages_named == [
        str(desk_pages[desk.desk_id]) for desk in plan.desks if desk.empty is None
    ]


def test_an_empty_desk_prints_no_row_and_the_quiet_desks_share_one_line() -> None:
    """§14.7 (owner, 18 Nov): index the active day; note the quiet once, not once a desk."""
    plan = _plan()
    quiet = [desk.name for desk in plan.desks if desk.empty is not None]
    assert len(quiet) >= 2, "the fixture day has quiet desks to note"
    pages = _pages(plan, desk_pages=_desk_pages())
    rows = [p for page in pages for p in page.primitives if p.group_id == "contents:list"]
    for desk in plan.desks:
        if desk.empty is not None:
            assert not [p for p in rows if desk.name in " ".join(line.text for line in p.lines)]
    text = " ".join(_texts(pages))
    assert "Nothing new today" not in text, "a hollow row is not indexed"
    sentences = [one for one in _texts(pages) if "quiet today" in one]
    assert len(sentences) == 1, sentences
    muted = {row.name for row in STYLE.desks if row.mute_when_quiet}
    assert all(name in sentences[0] for name in quiet if name not in muted), sentences[0]
    assert not any(name in sentences[0] for name in muted), sentences[0]


def test_the_running_head_states_the_day_s_shape_in_its_own_terms() -> None:
    """§14.7 rung 2: the page says what kind of day it was — desks alive, minutes to read."""
    plan = _plan()
    alive = sum(1 for desk in plan.desks if desk.item_ids)
    read = plan.extent.read
    text = " ".join(_texts(_pages(plan, desk_pages=_desk_pages())))
    assert f"{alive} desks" in text, text
    if read:
        assert f"{format_minutes(read)} min to read" in text, text
    legacy = _plan().model_copy(update={"desks": []})
    legacy_text = " ".join(_texts(_pages(legacy, desk_pages={})))
    assert "desk" not in legacy_text.split("In this edition")[1][:40], "no shape without desks"


def test_the_quiet_line_names_the_quiet_desks_from_their_reasons() -> None:
    """The line is built from each desk's `no_new_items` reason, in the reader's order."""
    plan = _plan()
    muted = {row.id for row in STYLE.desks if row.mute_when_quiet}
    quiet = [
        desk.name for desk in plan.desks if desk.empty is not None and desk.desk_id not in muted
    ]
    sentences = [
        one for one in _texts(_pages(plan, desk_pages=_desk_pages())) if "quiet today" in one
    ]
    if not quiet:
        assert not sentences
        return
    sentence = sentences[0]
    listed = [word.strip(" .") for name in quiet for word in [name] if name in sentence]
    assert listed == quiet, sentence
    assert sentence.index(quiet[0]) <= sentence.index(quiet[-1]), "the reader's order"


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
    """Decision 26: the desk line reads the same printed owner as the cover.

    Re-pinned (Cover2, 24 Nov): the old assertion checked `given_minutes` and the plan's
    `usual` room share — numbers the reader never got. The printed `desk.<id>.read` key is
    now the only figure on this line, and an unusual room prints a sentence without a number.
    """
    plan = _plan()
    text = " ".join(_texts(_pages(plan, desk_pages=_desk_pages())))
    for desk in plan.desks:
        number = plan.ledger.numbers.get(f"desk.{desk.desk_id}.read")
        if number is not None and format_minutes(number.value):
            assert f"{format_minutes(number.value)} min" in text, desk.desk_id
    # Amendment 27: the desk's room reason is a colophon fact, not contents prose.
    assert "opens the paper" not in text
    assert "runs long today" not in text


@pytest.mark.parametrize("frame_id", ("a4", "phone"))
def test_a_desk_with_zero_printed_minutes_has_no_bare_min_unit(frame_id: str) -> None:
    """AD cover3 auto-reject: a unit without a value prints no unit.

    Scoped Merge5 exception (OakNova, 24 Nov): the one owner of the contents row's
    duration string, `flow.desk_format.detail`, drops the minutes segment when the printed
    figure rounds below a quarter minute. Both frames compose p02, so the reader never
    sees `Briefing · 9 stories · min`.
    """
    plan = _plan()
    numbers = {
        f"desk.{desk.desk_id}.printed": LedgerNumber(
            key=f"desk.{desk.desk_id}.printed",
            value=0,
            unit="minutes",
            sitting_minutes=int(plan.ledger.sitting.value),
        )
        for desk in plan.desks
    }
    ledger = plan.ledger.model_copy(update={"numbers": {**plan.ledger.numbers, **numbers}})
    plan = plan.model_copy(update={"ledger": ledger})
    for desk in plan.desks:
        line = desk_flow.detail(STYLE, desk, len(desk.item_ids), ledger=ledger).text
        assert "min" not in line, line
    texts = _texts(_pages(plan, frame_id=frame_id, desk_pages=_desk_pages()))
    assert not [text for text in texts if " · min" in text], texts


def test_the_contents_prints_no_order_note() -> None:
    """The desk rows state the order; the sentence about it is not printed."""
    pages = _pages(desk_pages=_desk_pages())
    text = " ".join(_texts(pages))
    assert "In reading order" not in text
    assert "order you set" not in text


def test_a_long_desks_page_still_states_its_fit_move_and_keeps_every_desk() -> None:
    """The module's promise: the fit moves apply to the desks list, and each desk prints once."""
    plan = _plan()
    short = _frame("a4").model_copy(update={"height_px": 430})
    pages = contents_pages(STYLE, plan, {i.item_id: i for i in _pool()}, CUTS, short, refs={})
    # Amendment 27 removed the repeated minutes band, so this short frame now fits
    # on one page with the column move; every desk still prints exactly once.
    assert len(pages) == 1
    codes = {move.code for page in pages for move in page.fit}
    assert "fit.contents_columns" in codes, codes
    assert codes <= {"fit.contents_columns", "fit.contents_tight"}, codes
    text = " ".join(_texts(pages))
    muted = {row.id for row in STYLE.desks if row.mute_when_quiet}
    for desk in plan.desks:
        if desk.empty is not None and desk.desk_id in muted:
            continue
        assert desk.name in text


def test_a_full_desks_page_with_no_room_condenses_its_lowest_rows_first() -> None:
    """§14.7: keep the foot margin by cutting the why lines before the desk rows or a page.

    A deliberately short phone frame: the full rows and the minutes still fit, but
    not the why lines. The page states `fit.contents_condensed`, prints every desk's minutes
    and the order note, and ends on its margin rather than spilling to a second page.
    """
    plan = _plan()
    # Amendment 13 prices one honest cut, so the desk minutes moved and the old 470 px
    # pin no longer condenses. Re-measured on this tree (PYTHONHASHSEED=0): 400 condenses,
    # 420 prints in full. The why lines are cut; minutes and the order note stay.
    phone = _frame("phone").model_copy(update={"height_px": 400})
    pages = contents_pages(STYLE, plan, {i.item_id: i for i in _pool()}, CUTS, phone, refs={})
    assert len(pages) == 1
    assert [move.code for move in pages[0].fit] == ["fit.contents_condensed"]
    text = " ".join(_texts(pages))
    assert "runs long today" not in text and "opens the paper" not in text, "why lines cut"
    assert "min to read" in text, "the printed minutes stay"
    assert "In reading order" not in text, "no order note on a short frame either"
    assert "order you set" not in text, "the settings sentence never reaches the reader"
    for desk in plan.desks:
        if desk.empty is None:
            assert desk.name in text, desk.desk_id
    box = inset(STYLE, phone, "contents")
    deepest = max(p.y_px + p.h_px for p in pages[0].primitives if p.role != "folio")
    assert box.bottom_px - deepest >= FOOT_AIR_PX


def _live_days():
    from app.curated.probes import review

    if not review.CORPUS.is_dir() and not review.REFETCHED.is_dir():
        pytest.skip("the private corpus is not available")
    return [
        (name, plan, {item.item_id: item for item in pool})
        for name, plan, pool in review.real_day_plans()
        if "-desks" in name
    ]


@pytest.mark.parametrize("frame_id", ["a4", "phone"])
def test_a_live_desks_contents_ends_with_its_foot_margin(frame_id: str) -> None:
    """§14.7 (owner, 18 Nov): the last line never sits inside the page's foot margin.

    The page uses its room — it must not go back to the 700 px void — and it stops
    `FOOT_AIR_PX` short of the foot, so no line is crammed against the edge.
    """
    frame = _frame(frame_id)
    box = inset(STYLE, frame, "contents")
    failures: list[str] = []
    for name, plan, by_id in _live_days():
        pages = contents_pages(STYLE, plan, by_id, CUTS, frame, refs={})
        if len(pages) > 1:
            failures.append(f"{name}/{frame_id}: {len(pages)} contents pages")
            continue
        deepest = max(p.y_px + p.h_px for p in pages[0].primitives if p.role != "folio")
        air = box.bottom_px - deepest
        if not FOOT_AIR_PX <= air <= FOOT_AIR_PX + 40:
            failures.append(f"{name}/{frame_id}: foot air {air}px, want {FOOT_AIR_PX}")
    assert not failures, failures


@pytest.mark.parametrize("frame_id", ["a4", "phone"])
def test_a_live_desks_contents_prints_every_desk_once(frame_id: str) -> None:
    """Every desk keeps its row, its format, and its minutes on the live day."""
    frame = _frame(frame_id)
    for name, plan, by_id in _live_days():
        if "live-2026-11-16-refetched" not in name:
            continue
        text = " ".join(_texts(contents_pages(STYLE, plan, by_id, CUTS, frame, refs={})))
        # Re-pinned (Cover2, 24 Nov): a More section that prints rows is never a quiet desk.
        # More's name is not in the quiet line, but its row count is printed in the index.
        more_prints = any(more.count for more in plan.rundown_more)
        muted = {row.id for row in STYLE.desks if row.mute_when_quiet}
        for desk in plan.desks:
            if desk.desk_id == "more" and more_prints:
                assert "more" in text.lower(), name
                continue
            if desk.empty is not None and desk.desk_id in muted:
                continue
            assert desk.name in text, (name, desk.desk_id)
            if desk.empty is None:
                assert format_name(STYLE, desk) in text, (name, desk.desk_id)


@pytest.mark.parametrize("frame_id", ["a4", "phone"])
def test_final_overflow_makes_more_active_in_contents(frame_id: str) -> None:
    """A final More count must take part in measured contents, not leave a quiet line."""
    plan = _plan()
    assert plan.ledger is not None
    assert next(desk for desk in plan.desks if desk.desk_id == "more").empty == "no_new_items"
    final = LedgerNumber(
        key="more.items", value=2, unit="items", sitting_minutes=60, item_ids=("short", "long")
    )
    ledger = plan.ledger.model_copy(update={"numbers": {**plan.ledger.numbers, final.key: final}})
    settled = plan.model_copy(update={"ledger": ledger})
    text = " ".join(_texts(_pages(settled, frame_id, desk_pages={**_desk_pages(), "more": 9})))
    assert "More is quiet today" not in text
    rows = [
        part
        for page in _pages(settled, frame_id, desk_pages={**_desk_pages(), "more": 9})
        for part in page.primitives
        if part.group_id == "contents:list"
    ]
    assert any("More" in " ".join(line.text for line in part.lines) for part in rows)


def test_the_phone_contents_head_sits_in_the_top_margin_and_clears_the_first_row() -> None:
    """A phone contents heading is one compact line at the top, not two lines touching row one."""
    pages = _pages(frame_id="phone")
    page = pages[0]
    frame = _frame("phone")
    head = [
        one
        for one in page.primitives
        if one.type == "text" and "In this edition" in " ".join(line.text for line in one.lines)
    ]
    assert len(head) == 1
    heading = head[0]
    assert heading.y_px >= 34, heading.y_px
    assert heading.y_px + heading.h_px <= frame.margin_top_px, (
        heading.y_px,
        heading.h_px,
        frame.margin_top_px,
    )
    assert len(heading.lines) == 1
    assert not [
        one for one in page.primitives if one.type == "rule" and one.y_px < frame.margin_top_px + 40
    ]


def test_a_settled_desk_row_reads_the_same_quarter_share_as_the_weight_chart() -> None:
    """F-013: the desk row and the weights band read one displayed quarter share."""
    plan = _plan()
    numbers = dict(plan.ledger.numbers)
    desk = next(one for one in plan.desks if one.empty is None)
    for suffix, value in (("read", 12.5), ("printed", 12.75)):
        key = f"desk.{desk.desk_id}.{suffix}"
        numbers[key] = LedgerNumber(
            key=key, value=value, unit="minutes", sitting_minutes=int(plan.ledger.sitting.value)
        )
    ledger = plan.ledger.model_copy(update={"numbers": numbers})
    line = desk_flow.detail(STYLE, desk, len(desk.item_ids), ledger=ledger)
    assert "12½ min" in line.text, line.text
    assert "12¾ min" not in line.text, line.text
    assert any(number.key.endswith(".read") for number in line.numbers)
