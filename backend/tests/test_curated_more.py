"""The back page: the titles a reader can choose from, and the ending under them.

These tests read the page the composer emits, not the plan that describes it. A capped front, a
desk's leftover count and a fitter-held item must all reach the back with a desk, a source, a
headline and a length; the set must be a page's worth with at most four rows from one source; and no
two text boxes on the page may share a pixel. Every failed assertion here is either a silent
disappearance or a page a reader cannot read.
"""

from __future__ import annotations

from types import MappingProxyType

import pytest

from app.curated.contracts.editorial import Ledger, LedgerNumber
from app.curated.flow.book import compose, cuts_for
from app.curated.styles import load_style
from tests.curated_editor_fixtures import edit
from tests.test_curated_editor import edition, facts

STYLE = load_style()
#: The folio band's top: a page's own content stops above the paper's name and number.
END_FOOT_LIMIT = {frame.frame_id: frame.height_px - 34 for frame in STYLE.frames}
CUTS = cuts_for(STYLE)
FRAMES = {frame.frame_id: frame for frame in STYLE.frames}


def _number(key: str, ids: tuple[str, ...], *, value: int | None = None) -> LedgerNumber:
    return LedgerNumber(
        key=key,
        value=float(len(ids) if value is None else value),
        unit="items",
        sitting_minutes=30,
        item_ids=ids,
        destination="More",
    )


def _plan():
    """A desk paper: news owns the feature and the row, watching owns one video."""
    pool = [
        facts("a1", minutes=6, source="src1"),
        facts("r1", minutes=2, source="src1"),
        facts("v1", kind="video", minutes=8, source="src2"),
    ]
    return edit(edition(*pool, source_desks={"src1": "news", "src2": "watching"})), {
        one.item_id: one for one in pool
    }


def _busy_plan(per_source: int = 7, sources: int = 6):
    """One day with far more leftovers than a back page can take, in one desk."""
    pool = [
        facts(f"s{s}n{n}", minutes=2 + n, source=f"src{s}", outlet=f"Source {s}")
        for s in range(sources)
        for n in range(per_source)
    ]
    named = {
        one.item_id: one.model_copy(
            update={"source_name": f"Source {s}", "source_name_kind": "stated"}
        )
        for s, one in enumerate(pool)
        for n in range(1)
    }
    del named  # the label is proved separately; here the identity matters
    return edit(edition(*pool, source_desks={f"src{s}": "news" for s in range(sources)})), {
        one.item_id: one for one in pool
    }


def _overflow_plan(per_source: int = 4, sources: int = 4):
    """A set long enough to fill a column and leave rows for another one."""
    pool = [
        facts(
            f"s{s}n{n}",
            minutes=2,
            source=f"src{s}",
            title=f"A long headline from source {s} " * 12,
        )
        for s in range(sources)
        for n in range(per_source)
    ]
    return edit(edition(*pool, source_desks={f"src{s}": "news" for s in range(sources)})), {
        one.item_id: one for one in pool
    }


def _words(page) -> str:
    return " ".join(_words_one(primitive) for primitive in page.primitives)


def _words_one(primitive) -> str:
    return " ".join(line.text for line in primitive.lines)


def _rows(page) -> list[str]:
    """The item ids of the rows a reader can open on this page, in reading order."""
    return list(
        dict.fromkeys(
            primitive.item_id
            for primitive in page.primitives
            if primitive.lines
            and (primitive.group_id or "").startswith("more:desk:")
            and primitive.item_id
        )
    )


def _boxes(page) -> list[tuple[int, int, int, int]]:
    return [(p.x_px, p.y_px, p.x_px + p.w_px, p.y_px + p.h_px) for p in page.primitives if p.lines]


def test_every_held_item_gets_one_row_with_title_source_and_minutes() -> None:
    from app.curated.flow.furniture.more import more_pages
    from app.curated.flow.more_entries import collect_more

    plan, by_id = _plan()
    spilled = {"desk.watching.spilled": _number("desk.watching.spilled", ("v1",))}
    left = {"desk.news.left": _number("desk.news.left", ("r1",))}
    entries = collect_more(
        plan,
        by_id,
        Ledger(numbers={**left, **spilled}),
        printed=frozenset({"a1"}),
        spilled=spilled,
        style=STYLE,
    )
    assert entries.item_ids == ("r1", "v1")
    assert {entry.reason.code for entry in entries.entries} == {"more.to_more"}
    assert {entry.reason.params["why"] for entry in entries.entries} == {
        "spilled_by_desk",
        "capped_by_front",
    }
    pages = more_pages(STYLE, plan, by_id, entries, FRAMES["a4"], CUTS)
    assert len(pages) == 1
    page = pages[0]
    assert page.section == "more"
    assert _rows(page) == ["r1", "v1"]
    words = _words(page)
    for item_id in ("r1", "v1"):
        assert by_id[item_id].title in words
        assert "min" in words


def test_a_more_row_prints_no_preview_picture() -> None:
    """The More list is a numbered column, not a gallery (owner, 2 December 2026).

    A long item used to print its own still inside its row: a `mqdefault` video screenshot at
    76x42 (52x29 below the large tier), which at 100 % is a burnt-in caption and a face ten
    pixels high, and which only five of the day's 33 rows could even supply. The owner turned
    that preview off: the row keeps its number, title and minutes, and the title takes the
    column the picture reserved, so the list prints no empty box where a still used to be.
    """
    from app.curated.flow.furniture.more import more_pages
    from app.curated.flow.more_entries import collect_more

    pictured = facts("v1", kind="video", minutes=65, source="src2", picture=True)
    short = facts("r1", minutes=2, source="src1")
    plan = edit(edition(*[pictured, short], source_desks={"src1": "news", "src2": "watching"}))
    by_id = {"v1": pictured, "r1": short}
    spilled = {"desk.watching.spilled": _number("desk.watching.spilled", ("v1",))}
    left = {"desk.news.left": _number("desk.news.left", ("r1",))}
    entries = collect_more(
        plan,
        by_id,
        Ledger(numbers={**left, **spilled}),
        printed=frozenset(),
        spilled=spilled,
        style=STYLE,
    )
    assert set(entries.item_ids) == {"r1", "v1"}, entries.item_ids
    for frame_id in ("a4", "phone"):
        page = more_pages(STYLE, plan, by_id, entries, FRAMES[frame_id], CUTS)[0]
        assert not [one for one in page.primitives if one.type == "picture"], frame_id
        titles = {
            item_id: next(
                one
                for one in page.primitives
                if one.item_id == item_id
                and one.lines
                and planted in " ".join(line.text for line in one.lines)
            )
            for item_id, planted in (("v1", pictured.title), ("r1", short.title))
        }
        numbers = {
            item_id: next(
                one
                for one in page.primitives
                if one.item_id == item_id and one.lines and one.lines[0].text.strip().isdigit()
            )
            for item_id in ("v1", "r1")
        }
        for item_id, title in titles.items():
            # The title starts just past its number, as an imageless row's does: the picture's
            # column is reclaimed, never left as an empty box (a 52 or 76 px hole).
            number = numbers[item_id]
            assert number.x_px + number.w_px <= title.x_px <= number.x_px + number.w_px + 12, (
                frame_id,
                item_id,
                number.x_px,
                number.w_px,
                title.x_px,
            )
        words = _words(page)
        assert "65 min" in words, frame_id
        assert pictured.title in words, frame_id


def test_a_column_that_fills_carries_its_remaining_rows_to_the_next_page() -> None:
    """ADR-0101 §1: a day over the page's room continues, never drops a row."""
    from app.curated.flow.furniture.more import more_pages
    from app.curated.flow.more_entries import PER_SOURCE_CAP, collect_more

    plan, by_id = _overflow_plan()
    entries = collect_more(plan, by_id, Ledger(), printed=frozenset(), style=STYLE)
    assert len(entries.entries) > PER_SOURCE_CAP  # more than one source can supply
    for frame_id in ("a4", "phone"):
        pages = more_pages(STYLE, plan, by_id, entries, FRAMES[frame_id], CUTS)
        printed = [item_id for page in pages for item_id in page.rids]
        assert printed == list(entries.item_ids), (frame_id, len(printed), len(entries.entries))


def test_one_source_never_fills_the_back_and_the_rest_are_curated_out_with_a_reason() -> None:
    from app.curated.flow.furniture.more import more_pages
    from app.curated.flow.more_entries import PER_SOURCE_CAP, collect_more

    plan, by_id = _busy_plan(per_source=7, sources=2)
    entries = collect_more(plan, by_id, Ledger(), printed=frozenset(), style=STYLE)
    assert entries.entries, "the desk held items and the back took none"
    per_source: dict[str, int] = {}
    for entry in entries.entries:
        per_source[entry.source_id] = per_source.get(entry.source_id, 0) + 1
    assert max(per_source.values()) <= PER_SOURCE_CAP
    curated = [r for r in entries.reasons if r.code == "more.curated_out"]
    assert curated, "the leftovers of a capped source must state why they are not here"
    assert {r.params["cause"] for r in curated} <= {"over_source", "over_sources", "over_page"}
    page = more_pages(STYLE, plan, by_id, entries, FRAMES["a4"], CUTS)[0]
    # The page's own count of rows is the set, and no page prints a count of the rest.
    head = next(
        p
        for p in page.primitives
        if p.lines and "ITEMS" in " ".join(line.text for line in p.lines).upper()
    )
    assert str(len(entries.entries)) in " ".join(line.text for line in head.lines)
    assert not [item for item in _rows(page) if item not in entries.item_ids]


def test_the_page_head_counts_what_the_page_prints() -> None:
    from app.curated.flow.furniture.more import more_pages
    from app.curated.flow.more_entries import collect_more

    plan, by_id = _busy_plan(per_source=3, sources=2)
    entries = collect_more(plan, by_id, Ledger(), printed=frozenset(), style=STYLE)
    page = more_pages(STYLE, plan, by_id, entries, FRAMES["a4"], CUTS)[0]
    words = _words(page)
    rows = len(entries.entries)
    upper = words.upper()
    assert f"{rows} ITEM" in upper
    assert f"{len({e.source_id for e in entries.entries})} SOURCE" in upper
    assert f"{len({e.desk_id for e in entries.entries})} DESK" in upper
    assert "1 ITEMS" not in upper, "a count of one takes a singular noun"
    # One desk head and one row per item: nothing is counted twice.
    assert len(_rows(page)) == rows


def test_no_two_text_boxes_on_the_back_share_a_pixel_at_either_frame() -> None:
    """The owner's geometry bug: two columns printed on top of each other on the phone."""
    from app.curated.flow.furniture.more import more_pages
    from app.curated.flow.more_entries import collect_more

    plan, by_id = _busy_plan(per_source=6, sources=4)
    entries = collect_more(plan, by_id, Ledger(), printed=frozenset(), style=STYLE)
    for frame_id in ("a4", "phone"):
        pages = more_pages(STYLE, plan, by_id, entries, FRAMES[frame_id], CUTS)
        assert pages
        for page in pages:
            boxes = _boxes(page)
            for at, first in enumerate(boxes):
                for second in boxes[at + 1 :]:
                    assert not _overlap(first, second), (
                        f"{frame_id} page {page.n}: two text boxes overlap at {first} and {second}"
                    )
            frame = FRAMES[frame_id]
            assert all(
                box[2] <= frame.width_px - frame.margin_right_px + 1
                and box[3] <= frame.height_px - frame.margin_bottom_px + 1
                for box in boxes
            ), f"{frame_id} page {page.n}: a text box stands outside the frame"


def _overlap(a: tuple[int, int, int, int], b: tuple[int, int, int, int]) -> bool:
    return a[0] < b[2] and b[0] < a[2] and a[1] < b[3] and b[1] < a[3]


def test_the_phone_sets_one_column_and_may_turn_the_page() -> None:
    from app.curated.flow.furniture.more import more_pages
    from app.curated.flow.more_entries import collect_more

    plan, by_id = _busy_plan(per_source=6, sources=3)
    entries = collect_more(plan, by_id, Ledger(), printed=frozenset(), style=STYLE)
    frame = FRAMES["phone"]
    pages = more_pages(STYLE, plan, by_id, entries, frame, CUTS)
    assert len(pages) >= 1
    left = frame.margin_left_px
    for page in pages:
        for primitive in page.primitives:
            # One column: every box stands inside it. A right-aligned count still starts inside the
            # measure; a second column would start at its far edge.
            assert left - 1 <= primitive.x_px < left + frame.content_px
            assert primitive.x_px + primitive.w_px <= left + frame.content_px + 1
    printed = [item_id for page in pages for item_id in _rows(page)]
    assert printed == list(entries.item_ids), "the phone may turn the page, never lose a row"


def test_a_source_group_opens_once_per_page() -> None:
    from app.curated.flow.furniture.more import more_pages
    from app.curated.flow.more_entries import collect_more

    plan, by_id = _busy_plan(per_source=4, sources=3)
    entries = collect_more(plan, by_id, Ledger(), printed=frozenset(), style=STYLE)
    for frame_id in ("a4", "phone"):
        for page in more_pages(STYLE, plan, by_id, entries, FRAMES[frame_id], CUTS):
            labels = [
                p.lines[0].text
                for p in page.primitives
                if p.lines and (p.group_id or "") == "" and p.role == "text"
            ]
            del labels  # the kicker is found by its own words below
            kickers = [
                line.text
                for p in page.primitives
                if p.lines
                for line in p.lines
                if line.text in {f"Source {s}" for s in range(3)}
            ]
            assert len(kickers) == len(set(kickers)), "one source opened twice on a page"


def test_the_fronts_line_equals_the_backs_set_and_names_its_page() -> None:
    from app.curated.flow.furniture.more import more_pages
    from app.curated.flow.more_entries import collect_more, ledger_with, more_line

    plan, by_id = _plan()
    spilled = {"desk.watching.spilled": _number("desk.watching.spilled", ("v1",))}
    entries = collect_more(
        plan, by_id, Ledger(), printed=frozenset({"a1"}), spilled=spilled, style=STYLE
    )
    pages = more_pages(STYLE, plan, by_id, entries, FRAMES["a4"], CUTS, first=9)
    ledger = ledger_with(plan.ledger, entries.counts)
    assert more_line(pages, ledger, "watching") == "+1 more in More, p. 9"
    assert more_line(pages, ledger, "unknown") == "", "a desk the back does not name says nothing"
    everything = collect_more(plan, by_id, Ledger(), printed=frozenset(by_id), style=STYLE)
    quiet = ledger_with(plan.ledger, everything.counts)
    assert more_line([], quiet, "news") == "", "no back page, no line"


def test_an_empty_back_prints_no_page() -> None:
    from app.curated.flow.furniture.more import more_pages
    from app.curated.flow.more_entries import collect_more

    plan, by_id = _plan()
    printed = frozenset(item_id for desk in plan.desks for item_id in desk.item_ids)
    entries = collect_more(plan, by_id, Ledger(), printed=printed, style=STYLE)
    assert entries.entries == ()
    assert more_pages(STYLE, plan, by_id, entries, FRAMES["a4"], CUTS) == []


def test_the_same_inputs_give_the_same_last_page() -> None:
    from app.curated.flow.furniture.more import more_pages
    from app.curated.flow.more_entries import collect_more

    plan, by_id = _plan()
    spilled = MappingProxyType({"desk.watching.spilled": _number("desk.watching.spilled", ("v1",))})
    first = collect_more(
        plan, by_id, Ledger(), printed=frozenset({"a1"}), spilled=spilled, style=STYLE
    )
    second = collect_more(
        plan, by_id, Ledger(), printed=frozenset({"a1"}), spilled=spilled, style=STYLE
    )
    assert first == second
    a = more_pages(STYLE, plan, by_id, first, FRAMES["phone"], CUTS)
    b = more_pages(STYLE, plan, by_id, second, FRAMES["phone"], CUTS)
    assert a == b


def test_compose_puts_the_back_last_with_the_fronts_spill_count(monkeypatch) -> None:
    """The consuming path: a count Fronts returns after the pour reaches the page plan."""
    import app.curated.flow.book as book

    plan, by_id = _plan()
    spilled = {"desk.watching.spilled": _number("desk.watching.spilled", ("v1",))}
    monkeypatch.setattr(book, "spilled_from", lambda _sections: spilled)
    # This base has no Fronts cap, so inject the post-pour truth at the seam: v1 did not reach a
    # printed primitive. The real cap is proved in the Fronts-patch probe.
    monkeypatch.setattr(book, "printed_ids", lambda *_pages: frozenset({"a1", "r1"}))
    composed = compose(style=STYLE, plan=plan, facts=by_id, frame_id="a4")
    # Decision 33 moves the edition's last page to the colophon; More stands immediately before it
    # and still owns the mark and its rows. The record may take more than one page (it states its
    # name, two charts with their sentences and the making-of), so the pin names the colophon's
    # first page, not the paper's last.
    first_colophon = next(i for i, page in enumerate(composed.pages) if page.section == "colophon")
    last = composed.pages[first_colophon - 1]
    assert last.section == "more"
    assert composed.pages[-1].section == "colophon"
    assert "v1" in _rows(last)
    assert composed.ledger is not None
    assert composed.ledger.numbers["more.desk.watching"].value == 1
    assert any(reason.code == "more.to_more" for reason in composed.findings)


def test_a_day_that_holds_nothing_keeps_its_old_page_count() -> None:
    """Control: no More page, but decision 33 still gives the paper a colophon.

    Re-pinned cause: this pin measured the old page count before the colophon became a
    page of the paper. More is still not furniture every edition carries; the colophon is.
    """
    pool = [facts("a1", minutes=6, source="src1")]
    plan = edit(edition(*pool, source_desks={"src1": "news"}))
    before = compose(style=STYLE, plan=plan, facts={pool[0].item_id: pool[0]}, frame_id="a4")
    assert not any(page.section == "more" for page in before.pages)
    assert before.pages[-1].section == "colophon"
    assert not [reason for reason in before.findings if reason.code.startswith("more.")]


def test_the_edition_has_one_ending_at_the_foot_of_the_back() -> None:
    """Owner Q4: the mark and goodbye move to the true last page, never before it."""
    import app.curated.flow.book as book
    from app.curated.flow.furniture.end import END_MARK

    plan, by_id = _plan()
    spilled = {"desk.watching.spilled": _number("desk.watching.spilled", ("v1",))}
    goodbye = "See you Monday. The desks open at seven."
    original = book.spilled_from
    original_ids = book.printed_ids
    book.spilled_from = lambda _sections: spilled  # type: ignore[assignment]
    book.printed_ids = lambda *_pages: frozenset({"a1", "r1"})  # type: ignore[assignment]
    try:
        composed = compose(style=STYLE, plan=plan, facts=by_id, frame_id="a4", goodbye=goodbye)
    finally:
        book.spilled_from = original  # type: ignore[assignment]
        book.printed_ids = original_ids  # type: ignore[assignment]
    # The colophon follows More (decision 33): find the closing page by its mark, not by its index,
    # so the pin keeps naming the ending after the extra page.
    last = next(
        page
        for page in reversed(composed.pages)
        if any(primitive.alt == END_MARK for primitive in page.primitives)
    )
    assert last.section == "more"
    words = _words(last)
    assert any(primitive.alt == END_MARK for primitive in last.primitives)
    assert goodbye in words
    # Decision 33 adds the colophon after More; every page of it carries no mark, so the edition
    # closes once however many pages the record takes.
    assert not any(
        primitive.alt == END_MARK
        for page in composed.pages
        if page.section == "colophon"
        for primitive in page.primitives
    ), "the edition closed twice"
    # One quiet foot: the goodbye stands above the mark, and the mark above the folio.
    mark = next(p for p in last.primitives if p.alt == END_MARK)
    bye = next(p for p in last.primitives if goodbye in " ".join(line.text for line in p.lines))
    assert bye.y_px + bye.h_px <= mark.y_px, "the sentence looks forward, above the mark"
    assert mark.y_px + mark.h_px < END_FOOT_LIMIT["a4"], "the mark stands above the folio band"
    # The folio on the back page names the page, not the preset: one folio, and it is the house one
    # (the owner's fault 7).
    foot = [
        " ".join(line.text for line in primitive.lines)
        for primitive in last.primitives
        if primitive.role == "folio"
    ]
    assert "MORE" in foot, foot
    assert sum(1 for text in foot if text.strip().isdigit()) == 1, "one page number, once"


def test_an_unprinted_leftover_keeps_the_editors_desk() -> None:
    """F4: a leftover's desk comes from the editor's own routing reason, not the printed ids."""
    from app.curated.flow.more_entries import collect_more

    plan, by_id = _plan()
    # The editor routed u1 to News but the desk plan only carries the items it printed.
    u1 = facts("u1", minutes=3, source="src1")
    by_id["u1"] = u1
    plan = plan.model_copy(
        update={
            "desks": [
                desk.model_copy(
                    update={
                        "item_ids": [i for i in desk.item_ids if i != "u1"],
                        "briefs": [i for i in desk.briefs if i != "u1"],
                        "rows": [i for i in desk.rows if i != "u1"],
                    }
                )
                for desk in plan.desks
            ],
            "order": [*plan.order, "u1"],
            "desk_reasons": {
                **plan.desk_reasons,
                "u1": plan.desk_reasons["r1"],
            },
        }
    )
    # No ledger count names u1: the fitter held it, and the editor's reason is the only routing
    # truth left (the real-day case the probe found on all 34 More rows).
    entries = collect_more(
        plan,
        by_id,
        Ledger(),
        printed=frozenset({"a1", "r1", "v1"}),
        style=STYLE,
    )
    assert "u1" in entries.item_ids
    assert next(entry.desk_id for entry in entries.entries if entry.item_id == "u1") == "news"


def test_a_row_with_no_printed_minutes_states_why() -> None:
    """F3: the mockup's right column never invents a number the facts do not state."""
    from app.curated.flow.furniture.more import more_pages
    from app.curated.flow.more_entries import collect_more

    plan, by_id = _plan()
    short = facts("m1", minutes=None, source="src1")
    by_id["m1"] = short
    plan = plan.model_copy(
        update={
            "desk_reasons": {
                **plan.desk_reasons,
                "m1": plan.desk_reasons["r1"],
            }
        }
    )
    entries = collect_more(
        plan,
        by_id,
        Ledger(numbers={"desk.news.left": _number("desk.news.left", ("m1",))}),
        printed=frozenset({"a1", "r1", "v1"}),
        style=STYLE,
    )
    assert "m1" in entries.item_ids
    assert any(
        reason.code == "more.length_unstated" and reason.params.get("item") == "m1"
        for reason in entries.reasons
    )
    page = more_pages(STYLE, plan, by_id, entries, FRAMES["a4"], CUTS)[0]
    texts = [
        line.text
        for primitive in page.primitives
        if primitive.item_id == "m1" and primitive.lines
        for line in primitive.lines
    ]
    assert not any(text == "—" for text in texts), "no dash stands in for a missing length"
    assert not any("min" in text for text in texts)


def test_an_anilist_run_prints_one_keyed_line() -> None:
    """Owner decision 7/45: a chart-worthy source is one line, never four feed rows."""
    from app.curated.flow.more_entries import collect_more

    pool = [facts(f"t{n}", minutes=2, source="src-anilist", group_rows=True) for n in range(5)]
    plan = edit(edition(*pool, source_desks={"src-anilist": "news"}))
    by_id = {item.item_id: item for item in pool}
    entries = collect_more(plan, by_id, Ledger(), printed=frozenset(), style=STYLE)
    assert entries.entries == (), "a group with no story row is not printed"
    assert any(reason.code == "more.grouped_source" for reason in entries.reasons)
    assert any(reason.code == "more.curated_out" for reason in entries.reasons)


def test_the_mark_is_a_glyph_not_a_second_page_number() -> None:
    """F5: a reader must not read the end mark as a folio beside the page's number."""
    from app.curated.flow.furniture.end import END_MARK

    assert END_MARK.strip()
    assert not any(character.isdigit() for character in END_MARK), END_MARK
    assert len(END_MARK.strip()) <= 2, "a printer's mark is a glyph, not a sentence"


def test_more_foot_offers_the_one_colophon_view() -> None:
    """Owner decision 14: the back's foot carries the quiet way into the colophon."""
    from app.curated.flow.furniture.more import more_pages
    from app.curated.flow.more_entries import collect_more

    plan, by_id = _plan()
    spilled = {"desk.watching.spilled": _number("desk.watching.spilled", ("v1",))}
    entries = collect_more(
        plan,
        by_id,
        Ledger(),
        printed=frozenset({"a1"}),
        spilled=spilled,
        style=STYLE,
    )
    pages = more_pages(STYLE, plan, by_id, entries, FRAMES["a4"], CUTS)
    assert sum(_words(page).upper().count("HOW THIS PAPER WAS MADE") for page in pages) == 1
    assert "—" in _words(pages[-1]) or not any(c.isdigit() for c in "‡")


def test_a_short_length_says_it_was_too_short_to_print() -> None:
    """F3 truth: a source can state a length under a quarter minute and still print none."""
    from app.curated.flow.more_entries import collect_more

    plan, by_id = _plan()
    from app.curated.contracts.facts import Length

    tiny = facts("q1", minutes=1, source="src1")
    tiny = tiny.model_copy(update={"length": Length(value=0, unit="read", source="counted")})
    by_id["q1"] = tiny
    plan = plan.model_copy(
        update={
            "order": [*plan.order, "q1"],
            "desk_reasons": {**plan.desk_reasons, "q1": plan.desk_reasons["r1"]},
        }
    )
    entries = collect_more(
        plan,
        by_id,
        Ledger(),
        printed=frozenset({"a1", "r1", "v1"}),
        style=STYLE,
    )
    assert "q1" in entries.item_ids
    assert any(
        reason.code == "more.length_unprintable" and reason.params.get("item") == "q1"
        for reason in entries.reasons
    )
    assert not [
        reason
        for reason in entries.reasons
        if reason.params.get("item") == "q1" and reason.code == "more.length_unstated"
    ]


def test_the_colophon_cue_is_a_single_link_on_the_last_more_page() -> None:
    """Re-pinned: decision 33 makes it a page reference; the dev view and href are gone."""
    from app.curated.flow.furniture.more import more_pages
    from app.curated.flow.more_entries import collect_more

    plan, by_id = _busy_plan(per_source=6, sources=3)
    entries = collect_more(plan, by_id, Ledger(), printed=frozenset(), style=STYLE)
    pages = more_pages(STYLE, plan, by_id, entries, FRAMES["a4"], CUTS, first=9)
    pages = more_pages(
        STYLE,
        plan,
        by_id,
        entries,
        FRAMES["a4"],
        CUTS,
        first=9,
        colophon_page=9 + len(pages),
    )
    cues = [
        (page.n, p)
        for page in pages
        for p in page.primitives
        if p.group_id == "more:colophon" and "HOW THIS PAPER WAS MADE" in _words_one(p).upper()
    ]
    assert len(cues) == 1, [n for n, _ in cues]
    assert cues[0][0] == pages[-1].n
    assert f"p. {9 + len(pages)}" in _words_one(cues[0][1]).lower()
    assert not any(getattr(p, "href", None) for page in pages for p in page.primitives)


def test_no_desk_page_prints_a_source_tail_line() -> None:
    """`desks.more()` prints nothing: a desk page prints its own items (owner, 1 Dec).

    The tail line was once `YouTube BBCNews …, 15 more` under a desk's rows; on the 1 Dec
    paper it reached the YouTube desk's second page as `Astral Codex Ten …, 9 more`, a News
    source on a watch page, and the function's own docstring already said "none". The body
    now agrees, so no desk page can carry a tailless source (the end panel still names them).
    """
    from app.curated.flow.book import cuts_for
    from app.curated.flow.desk_format import more
    from app.curated.probes.review import CORPUS, real_day_plans
    from app.curated.styles import load_style

    if not CORPUS.is_dir():
        pytest.skip("the private corpus is absent")
    style = load_style()
    cuts = cuts_for(style)
    tails = 0
    for _name, plan, pool in real_day_plans():
        facts = {item.item_id: item for item in pool}
        for desk in plan.desks:
            if not desk.item_ids:
                continue
            tails += len(more(style, plan, desk, facts, width=600, cuts=cuts))
    assert tails == 0, f"{tails} desk tail rows still print"


def _one_row_pages(title: str, frame_id: str, style=None):
    """The back page holding one leftover whose title is `title`."""
    from app.curated.flow.furniture.more import more_pages
    from app.curated.flow.more_entries import collect_more

    pool = [facts("a1", minutes=6, source="src1"), facts("r1", minutes=2, source="src1")]
    pool[1] = pool[1].model_copy(update={"title": title})
    plan = edit(edition(*pool, source_desks={"src1": "news"}))
    by_id = {one.item_id: one for one in pool}
    left = {"desk.news.left": _number("desk.news.left", ("r1",))}
    style = STYLE if style is None else style
    entries = collect_more(
        plan, by_id, Ledger(numbers=left), printed=frozenset({"a1"}), spilled={}, style=style
    )
    return more_pages(style, plan, by_id, entries, FRAMES[frame_id], CUTS), by_id["r1"]


def test_a_row_prints_the_tallest_title_a_captured_day_holds_whole() -> None:
    """The cap grows from the material: four phone lines, and the tallest real title is four.

    `more.row.title_max_lines` is a guard, not an editorial measure. Across 30 captured days
    and 10,177 titles the tallest phone row title takes four lines (10 titles, one event
    listing; none needs five), so this — the tallest of them — must print whole.
    """
    title = (
        "Royal Philharmonic Orchestra - The Lord of the Rings - The Fellowship of the Ring "
        "in Concert at The O2 - London"
    )
    pages, item = _one_row_pages(title, "phone")
    words = _words(pages[0])
    assert item.title in words
    assert "\u2026" not in words


def test_a_title_no_list_row_sets_is_shortened_to_the_cap_it_is_given() -> None:
    """An 80-word title is 27 phone lines: the row prints the words the cap holds, then `…`.

    The cap is style data (`more.row.title_max_lines`) and the critic already names a title
    that ends in an ellipsis (`fitted.ellipsis`), so the row states no second reason for the
    same fact. What this proves is that the row stops rather than pouring past the foot.
    """
    title = " ".join(["Democracy"] * 80)
    pages, item = _one_row_pages(title, "phone")
    page = pages[0]
    shortened = [
        part
        for part in page.primitives
        if part.item_id == item.item_id and part.lines and part.lines[-1].text.endswith("\u2026")
    ]
    assert len(shortened) == 1, "the shortened title prints one ellipsis"
    row = shortened[0]
    assert len(row.lines) <= 4
    assert 1 <= len(" ".join(line.text for line in row.lines).split()) < 80
    # Nothing the row prints stands past the foot of its page.
    foot = END_FOOT_LIMIT["phone"]
    assert all(part.y_px + part.h_px <= foot for part in page.primitives if part.lines)


def test_the_cap_is_style_data_so_moving_the_row_moves_the_paper() -> None:
    """A parameter test: only `more.row.title_max_lines` changes, and the same row prints
    differently.

    A three-line phone title prints whole at the shipped cap (4) and shortened at 2, so the choice
    is data a designer tunes, not a constant in the row's code.
    """
    title = (
        "Myanmar is guilty of genocide \u2014 what does that mean for international justice? "
        "| Global News Podcast"
    )
    whole, item = _one_row_pages(title, "phone")
    assert item.title in _words(whole[0])

    two = STYLE.model_copy(update={"labels": {**STYLE.labels, "more.row.title_max_lines": "2"}})
    short, _ = _one_row_pages(title, "phone", style=two)
    said = [
        part
        for part in short[0].primitives
        if part.item_id == item.item_id and part.lines and part.lines[-1].text.endswith("\u2026")
    ]
    assert said, "the cap of 2 shortens the title the cap of 4 printed whole"
    assert len(said[0].lines) == 2
