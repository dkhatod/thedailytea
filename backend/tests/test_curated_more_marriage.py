"""The last cup: one honest sum, one row per line, art without boxes, a designed thin page.

These are consumer-level falsifiers for the More marriage. They read the page plan a
reader draws, using real plan/fact fixtures, so a helper that agrees with itself cannot
make them pass.
"""

from __future__ import annotations

from datetime import UTC
from itertools import pairwise

import pytest

from app.curated.contracts.editorial import Ledger
from app.curated.flow.book import cuts_for
from app.curated.flow.furniture import more as furniture
from app.curated.flow.more_entries import collect_more
from app.curated.styles import load_style
from tests.curated_editor_fixtures import edit, facts
from tests.test_curated_editor import edition

STYLE = load_style()
CUTS = cuts_for(STYLE)
A4 = next(frame for frame in STYLE.frames if frame.frame_id == "a4")
PHONE = next(frame for frame in STYLE.frames if frame.frame_id == "phone")


def _number(key: str, ids: tuple[str, ...], *, value: float | None = None):
    from app.curated.contracts.editorial import LedgerNumber

    return LedgerNumber(
        key=key,
        value=float(len(ids) if value is None else value),
        unit="items",
        sitting_minutes=30,
        item_ids=ids,
        destination="More",
    )


def _compose(
    pool: list, *, printed: frozenset[str] = frozenset(), frame=A4, coming_up=(), reasons=None
):
    plan = edit(edition(*pool, source_desks={one.source_id: "news" for one in pool}))
    if coming_up or reasons:
        plan = plan.model_copy(
            update={
                "coming_up": tuple(coming_up) if coming_up else plan.coming_up,
                "rundown_reasons": reasons or plan.rundown_reasons,
            }
        )
    ids = tuple(one.item_id for one in pool)
    numbers = dict(plan.ledger.numbers)
    numbers["desk.news.left"] = _number("desk.news.left", ids)
    from app.curated.contracts.editorial import LedgerNumber

    for item in pool:
        for suffix in ("source", "printed", "more"):
            key = f"item.{item.item_id}.{suffix}"
            if item.length is None:
                numbers.pop(key, None)
                continue
            numbers[key] = LedgerNumber(
                key=key,
                value=float(item.length.value),
                unit="minutes",
                sitting_minutes=30,
                destination=None,
            )
    plan = plan.model_copy(update={"ledger": Ledger(numbers=numbers)})
    by_id = {one.item_id: one for one in pool}
    entries = collect_more(
        plan, by_id, plan.ledger, printed=printed, spilled={}, frame_id=frame.frame_id, style=STYLE
    )
    return plan, by_id, entries, furniture.more_pages(STYLE, plan, by_id, entries, frame, CUTS)


def _text(primitive) -> str:
    return " ".join(line.text for line in primitive.lines)


def _page_text(page) -> str:
    return " ".join(_text(primitive) for primitive in page.primitives)


def _unit(text: str, *, starts: bool = False, source: str = "src1", hold: int = 0):
    parts = furniture.render(STYLE, "more-row", {"item.title": text, "item.length": ""}, 300, CUTS)
    return furniture._Unit(
        tuple(parts), tuple(furniture.blank(parts)), starts=starts, source=source, hold=hold
    )


def test_monument_sums_only_the_priced_minutes_on_printed_rows() -> None:
    pool = [
        facts("p1", minutes=65, source="src1"),
        facts("p2", minutes=58, source="src1"),
        facts("u1", minutes=None, source="src1"),
    ]
    _, _, _, pages = _compose(pool)
    page = pages[0]
    assert "123" in _page_text(page)
    assert "min" in _page_text(page)
    unpriced = [p for p in page.primitives if "u1" in (p.item_id or "")]
    assert not any("min" in _text(p) for p in unpriced)

    _, _, _, quiet = _compose([facts("u2", minutes=None, source="src1")])
    assert not [p for p in quiet[0].primitives if p.size_px and p.size_px >= 60]


def test_missing_length_prints_nothing_not_a_dash() -> None:
    pool = [facts("u1", minutes=None, source="src1"), facts("p1", minutes=2, source="src1")]
    _, _, _, pages = _compose(pool)
    words = _page_text(pages[0])
    assert "—" not in words
    assert words.count("2 min") == 1


def test_counts_and_numbers_follow_the_printed_lines_after_folds() -> None:
    pool = [
        facts("a1", minutes=2, title="Same", source="src1"),
        facts("a2", minutes=2, title="Same", source="src1"),
        facts("b1", minutes=2, title="Other", source="src1"),
    ]
    plan, _by_id, entries, pages = _compose(pool)
    assert len(entries.entries) == 2, "the duplicate title is one printed line"
    page = pages[0]
    numbers = [
        _text(p) for p in page.primitives if p.group_id and p.group_id.startswith("more:number:")
    ]
    assert len(numbers) == len(entries.entries)
    assert numbers == ["01", "02"]
    head = " ".join(_text(p) for p in page.primitives if p.group_id == "more:head")
    assert "2 ITEM" in head.upper()
    assert "1 ITEM" not in head.upper()
    ledger_count = plan.ledger.numbers.get("more.desk.news")
    assert ledger_count is None or int(ledger_count.value) == len(entries.entries)


def test_batches_and_duplicate_titles_fold_with_every_id_in_the_reason() -> None:
    pool = [
        facts(
            "e7",
            kind="episode",
            minutes=2,
            series="The Apothecary Diaries",
            series_id="s1",
            episode=7,
            source="src1",
            title="The Apothecary Diaries: Episode 7",
        ),
        facts(
            "e8",
            kind="episode",
            minutes=2,
            series="The Apothecary Diaries",
            series_id="s1",
            episode=8,
            source="src1",
            title="The Apothecary Diaries: Episode 8",
        ),
        facts("d1", minutes=None, title="Coming up on your list", source="src1"),
        facts("d2", minutes=None, title="Coming up on your list", source="src1"),
    ]
    _, _, entries, pages = _compose(pool)
    titles = [entry.title for entry in entries.entries]
    assert any("Ep 7\u20138" in title for title in titles)
    assert sum(1 for title in titles if "Coming up on your list" in title) == 1
    codes = {reason.code for reason in entries.reasons}
    assert {"more.batch_line", "more.duplicate_title"} <= codes
    for reason in entries.reasons:
        if reason.code in ("more.batch_line", "more.duplicate_title"):
            assert "," in str(reason.params.get("item_ids", ""))
    assert "\u00d72" in _page_text(pages[0])


def test_a_short_group_is_never_split_when_a_column_ends_on_its_head() -> None:
    taken = [_unit("filler"), _unit("head", starts=True, source="src2", hold=2)]
    left = [
        _unit("one", source="src2"),
        _unit("two", source="src2"),
        _unit("next", starts=True, source="src3"),
    ]
    furniture._with_its_row(taken, left)
    assert [unit.source for unit in taken[-3:]] == ["src2", "src2", "src2"]
    assert left[0].starts and left[0].source == "src3"


def test_thin_more_is_one_page_with_a_typographic_index_to_the_foot() -> None:
    pool = [facts(f"u{n}", minutes=None, source="src1") for n in range(4)]
    _, _, _, pages = _compose(pool)
    assert len(pages) == 1, "a thin day shares one page; it does not turn one over"
    page = pages[0]
    content = [
        p for p in page.primitives if (p.group_id or "").startswith(("more:desk:", "more:note"))
    ]
    top = min(p.y_px for p in content)
    bottom = max(p.y_px + p.h_px for p in content)
    colophon = max(
        p.y_px + p.h_px for p in page.primitives if (p.group_id or "") == "more:colophon"
    )
    assert (bottom - top) / (colophon - top) >= 0.75, (top, bottom, colophon)
    assert any((p.group_id or "") == "more:note" for p in content)


def test_the_length_tiers_print_type_only() -> None:
    """A long item's row keeps its length tier and prints no preview picture.

    The owner turned the More previews off (2 December 2026): the tier forms carried the
    item's own still at 52 and 76 px wide, and a video's `mqdefault` screenshot is not a
    picture at that size. The tier still ranks a row by its minutes, and the row is type.
    """
    blocks = STYLE.blocks
    for name in ("more-row-mid", "more-row-large"):
        assert name in blocks

        def walk(primitives):
            for primitive in primitives:
                if getattr(primitive, "type", "") == "picture":
                    yield primitive
                yield from walk(getattr(primitive, "children", ()))

        assert not list(walk(blocks[name].primitives)), name
    pool = [facts("p1", minutes=65, kind="video", picture=True, source="src1")]
    _, _, _, pages = _compose(pool)
    assert not [p for page in pages for p in page.primitives if p.type == "picture"]
    words = _page_text(pages[0])
    assert "A title for p1" in words and "65 min" in words


def test_a_pictured_row_prints_no_empty_picture_box() -> None:
    """The row keeps the picture's column: the title starts just past its number.

    With the preview off, the 76 px the still held is given back to the headline. A row that
    reserved the column and printed nothing there would be the empty box the owner saw.
    """
    pool = [
        facts("p1", minutes=65, picture=True, source="src1"),
        facts("p2", minutes=2, picture=False, source="src1"),
    ]
    for frame in (A4, PHONE):
        _, _, _, pages = _compose(pool, frame=frame)
        page = pages[0]
        assert not [p for p in page.primitives if p.type == "picture"], frame.frame_id
        for item_id in ("p1", "p2"):
            number = next(
                p
                for p in page.primitives
                if p.item_id == item_id and p.lines and p.lines[0].text.strip().isdigit()
            )
            title = next(
                p
                for p in page.primitives
                if p.item_id == item_id and p.lines and f"A title for {item_id}" in _text(p)
            )
            assert number.x_px + number.w_px <= title.x_px <= number.x_px + number.w_px + 12, (
                frame.frame_id,
                item_id,
                number.x_px,
                number.w_px,
                title.x_px,
            )


def test_coming_up_prints_only_with_real_items_and_once_at_mores_foot() -> None:
    pool = [facts("u1", minutes=2, source="src1")]
    _, _, _, empty = _compose(pool, coming_up=())
    assert "COMING UP" not in _page_text(empty[0]).upper()
    _, _, _, filled = _compose(pool, coming_up=("u1",))
    hits = [
        p
        for p in filled[-1].primitives
        if "COMING UP" in _text(p).upper() or "A title for u1" in _text(p)
    ]
    assert hits
    assert sum(1 for p in hits if "COMING UP" in _text(p).upper()) == 1


def test_a_refused_transcript_keeps_its_reason_in_more() -> None:
    from app.curated.contracts.common import Reason

    pool = [facts("t1", minutes=None, source="src1")]
    reasons = {"t1": Reason(kind="editor", code="lead_refused", params={"form": "transcript"})}
    _, _, entries, _pages = _compose(pool, reasons=reasons)
    assert any(
        reason.code == "lead_refused" and reason.params.get("form") == "transcript"
        for reason in entries.reasons
    )


def test_more_source_heads_use_a_facts_display_name_not_a_domain() -> None:
    pool = [
        facts(
            f"a{n}",
            minutes=2,
            source="src1",
            title=f"Story {n}",
            outlet="hnrss",
        ).model_copy(update={"source_name": "masnick.com", "source_name_kind": "domain"})
        for n in range(3)
    ]
    _, _, entries, pages = _compose(pool)
    assert all(entry.source != "masnick.com" for entry in entries.entries)
    assert (
        "MASNICK.COM"
        not in " ".join(
            line.text for page in pages for part in page.primitives for line in part.lines
        ).upper()
    )


def test_numbers_follow_reading_order_across_columns() -> None:
    pool = [
        facts(
            f"i{n}",
            minutes=2,
            source=f"src{n // 5}",
            title=f"A numbered story {n} from source {n // 5}",
        )
        for n in range(18)
    ]
    _, _, _, pages = _compose(pool)
    page = pages[0]
    numbers = [
        (p.x_px, p.y_px, p.lines[0].text)
        for p in page.primitives
        if (p.group_id or "").startswith("more:number:")
    ]
    reading = [text for _x, _y, text in sorted(numbers, key=lambda item: (item[0], item[1]))]
    assert reading == [f"{n:02d}" for n in range(1, len(numbers) + 1)]


def test_desk_head_counts_numbered_rows_not_group_notes() -> None:
    """A desk head states how many numbered rows stand under it, and one row is one line.

    Re-derived at ADR-0134 §1.12. The case used to find a head's count by scanning for "a digit
    after a non-digit", which held while the pool printed under two heads and a desk head was the
    only digit on the page. A source no longer names a desk, so an AniList *story* now prints under
    the News head by the kind it states — and the page's own numeral (a break-out's count) is a
    digit after a non-digit too. The count is therefore read per desk, from the rows' own groups:
    a head owes the number of rows the page actually numbers under it.
    """
    pool = [
        facts(
            f"a{n}",
            minutes=2,
            source="src1",
            title=f"Airi show {n}",
            outlet="AniList",
        ).model_copy(update={"source_name": "AniList", "source_name_kind": "label"})
        for n in range(5)
    ] + [facts(f"b{n}", minutes=2, source="src2", title=f"Story {n}") for n in range(2)]
    _, _, entries, pages = _compose(pool)
    assert not [entry for entry in entries.entries if entry.reason.code == "more.grouped_source"]
    primitives = [part for part in pages[0].primitives if part.lines]
    numbered = [part for part in primitives if (part.group_id or "").startswith("more:number:")]
    assert len(numbered) == 6, f"one line per printed row, numbered: {len(numbered)}"
    per_desk: dict[str, int] = {}
    for part in numbered:
        assert part.group_id is not None
        per_desk[part.group_id.split(":")[2]] = per_desk.get(part.group_id.split(":")[2], 0) + 1
    assert len(per_desk) == 1, "a story with no stated shape prints under News: no names a desk"
    for desk, count in per_desk.items():
        first = next(
            at
            for at, part in enumerate(primitives)
            if (part.group_id or "").startswith(f"more:number:{desk}:")
        )
        states = [_text(part) for part in primitives[:first] if _text(part).isdigit()]
        assert str(count) in states, (
            f"the {desk} head states {states}, and the page numbers {count} rows under it"
        )


def test_monument_words_say_what_the_number_means() -> None:
    pool = [facts("p1", minutes=65, source="src1"), facts("p2", minutes=58, source="src1")]
    _, _, _, pages = _compose(pool)
    words = _page_text(pages[0])
    assert STYLE.labels["more.monument.words"].lower() in words.lower()
    import re

    assert not re.search(r"\bMIN\b", words.upper().split("MORE")[1][:40])


def test_a_source_group_without_a_story_row_is_not_printed() -> None:
    pool = [
        facts(
            f"a{n}",
            minutes=2,
            source="src1",
            title=f"Airi show {n}",
            outlet="AniList",
        ).model_copy(update={"source_name": "AniList", "source_name_kind": "label"})
        for n in range(5)
    ]
    _, _, entries, _ = _compose(pool)
    assert not [entry for entry in entries.entries if entry.reason.code == "more.grouped_source"]


def test_one_title_size_per_anatomy() -> None:
    pool = [
        facts("p1", minutes=65, source="src1", title="A long priced story"),
        facts("p2", minutes=12, source="src1", title="A short priced story"),
        facts("u1", minutes=None, source="src1", title="An unpriced story"),
    ]
    _, _, _, pages = _compose(pool)
    sizes = {
        p.size_px
        for p in pages[0].primitives
        if (p.group_id or "").startswith("more:desk:")
        and p.lines
        and not p.lines[0].text.endswith(" min")
    }
    assert len(sizes) == 1, sizes


def test_continuation_page_has_no_quarter_of_dead_text_area() -> None:
    pool = [
        facts(
            f"i{n}",
            minutes=2,
            source=f"src{n // 4}",
            title=f"A long story from source {n // 4} " * 12,
        )
        for n in range(30)
    ]
    _, _, _, pages = _compose(pool)
    page = pages[-1]
    rows = [
        p for p in page.primitives if (p.group_id or "").startswith(("more:desk:", "more:note"))
    ]
    cue = [p for p in page.primitives if (p.group_id or "") == "more:colophon"]
    assert rows and cue
    top = min(p.y_px for p in rows)
    bottom = max(p.y_px + p.h_px for p in rows)
    cue_top = min(p.y_px for p in cue)
    assert (cue_top - bottom) / (bottom - top) <= 0.25


def test_goodbye_does_not_name_a_later_weekday_when_tomorrow_has_no_slot() -> None:
    from datetime import datetime

    from app.curated.flow.furniture.end import goodbye_words

    schedule = {"schema": 1, "days": [1, 2, 3, 4, 5], "time": "06:30", "timezone": "UTC"}
    saturday = datetime(2026, 11, 28, 7, 0, tzinfo=UTC)
    assert goodbye_words(schedule, saturday) == ""
    monday_eve = datetime(2026, 11, 30, 7, 0, tzinfo=UTC)
    assert "Tuesday" in goodbye_words(schedule, monday_eve)


def test_thin_page_prints_a_name_and_count_once() -> None:
    pool = [facts(f"u{n}", minutes=None, source="src1") for n in range(4)]
    _, _, _, pages = _compose(pool)
    texts = [p.lines[0].text for p in pages[0].primitives if p.lines]
    assert texts.count("ANA RUIZ") == 1
    assert texts.count("4") <= 1


def test_thin_note_comes_from_the_structured_reason() -> None:
    pool = [facts(f"u{n}", minutes=None, source="src1") for n in range(4)]
    _, _, _, pages = _compose(pool)
    note = [p for p in pages[0].primitives if (p.group_id or "") == "more:note"]
    assert note
    assert "ran out of room" in _text(note[0])


if __name__ == "__main__":
    pytest.main([__file__])


def test_a_head_is_never_the_last_unit_of_a_column() -> None:
    taken = [_unit("filler"), _unit("head", starts=True, source="src2", hold=1)]
    left = [
        _unit("next head", starts=True, source="src3", hold=1),
        _unit("row", source="src3"),
    ]
    furniture._with_its_row(taken, left)
    assert not taken[-1].starts
    assert left == [] or left[0].starts is False or len(left) < len(taken)


def test_row_rhythm_is_fixed_from_head_to_last_row() -> None:
    pool = [
        facts(f"i{n}", minutes=2, source="src1", title=f"A calm numbered row {n}") for n in range(8)
    ]
    _, _, _, pages = _compose(pool)
    page = pages[0]
    all_numbers = [p for p in page.primitives if (p.group_id or "").startswith("more:number:")]
    column = max({p.x_px for p in all_numbers}, key=lambda x: sum(p.x_px == x for p in all_numbers))
    numbers = sorted((p for p in all_numbers if p.x_px == column), key=lambda p: p.y_px)
    gaps = {b.y_px - a.y_px for a, b in pairwise(numbers)}
    head = next(
        p
        for p in page.primitives
        if p.lines
        and p.x_px == column
        and p.size_px == 12
        and p.lines[0].text.isupper()
        and p.group_id is None
    )
    first = min((p for p in numbers if p.x_px == numbers[0].x_px), key=lambda p: p.y_px)
    head_gap = first.y_px - (head.y_px + head.h_px)
    assert len(gaps) == 1
    assert head_gap <= next(iter(gaps)), (head_gap, gaps)


def test_group_head_follows_proximity_law() -> None:
    pool = [
        facts(f"i{n}", minutes=2, source=f"src{n // 4}", title=f"A grouped row {n}")
        for n in range(12)
    ]
    _, _, _, pages = _compose(pool)
    for page in pages:
        ordered = sorted(page.primitives, key=lambda p: (p.x_px, p.y_px))
        heads = [
            p
            for p in ordered
            if p.group_id is None
            and p.lines
            and p.lines[0].text.isupper()
            and p.size_px in (12, 18)
        ]
        for head in heads:
            above = [
                p.y_px + p.h_px
                for p in ordered
                if p.x_px == head.x_px and p.y_px + p.h_px <= head.y_px
            ]
            below = [
                p.y_px
                for p in ordered
                if p.x_px == head.x_px
                and p.y_px >= head.y_px + head.h_px
                and (p.group_id or "").startswith("more:number:")
            ]
            if not above or not below:
                continue
            gap_above = head.y_px - max(above)
            gap_below = min(below) - (head.y_px + head.h_px)
            assert gap_below < gap_above, (head.lines[0].text, gap_above, gap_below)


def test_every_non_last_more_page_is_eighty_five_percent_filled() -> None:
    """The phone is where this day splits, so the phone is where the fill rule is proved.

    A4 holds its ten rows on one page now that a row's title takes at most four lines
    (`more.row.title_max_lines`): the fixture's 408-character title used to make the same day
    spill at A4 too, and no row prints a title that long any more.
    """
    pool = [
        facts(
            f"i{n}",
            minutes=2,
            source=f"src{n // 6}",
            title=f"A grouped story from source {n // 6} " * 12,
        )
        for n in range(34)
    ]
    _, _, _, pages = _compose(pool, frame=PHONE)
    assert len(pages) > 1
    bottom_line = PHONE.height_px - PHONE.margin_bottom_px - furniture.END_FOOT_AIR_PX
    for page in pages[:-1]:
        content = [p for p in page.primitives if (p.group_id or "").startswith("more:")]
        assert content
        top = min(p.y_px for p in content)
        bottom = max(p.y_px + p.h_px for p in content)
        assert (bottom - top) / (bottom_line - top) >= 0.85, (page.n, top, bottom, bottom_line)
