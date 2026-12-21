"""A thin day's contents and the edition's close are composed, not left over (round 9).

§12.4: a hole is a defect anywhere on the page, and breathing room is deliberate and in fixed
amounts. So a quiet contents page may not scatter its blocks across the page with arbitrary
gaps, and the end page's closing field above the printer's mark must be stated, not left as
what the page happened to have left. These tests read the composed page plan on the captured
days, and fail on a gap the page does not account for.
"""

from __future__ import annotations

from datetime import UTC, datetime

import pytest

from app.curated.contracts.page_plan import Page
from app.curated.flow import compose
from app.curated.flow.book import cuts_for
from app.curated.flow.furniture.contents import contents_pages
from app.curated.flow.furniture.end import END_MARK
from app.curated.flow.furniture.head import inset
from app.curated.styles import load_style

#: F5 (23 Nov): the end mark is a glyph, not "- 30 -". The five literal pins below now
#: follow END_MARK: a reader read "- 30 -" as a second folio beside the page's number.
#: Decision 34 makes it a drawn rule box, so the pins find the mark by `alt`, not by text.
STYLE = load_style()
CUTS = cuts_for(STYLE)

#: The quietest captured days: the quiet one-desk edition and the no-pictures rundown day.
QUIET = ("quiet-2026-11-10-desks", "nopictures-2026-11-13-desks")
HEAVY = "live-2026-11-16-refetched-desks"


def _days():
    from app.curated.probes import review

    if not review.CORPUS.is_dir() and not review.REFETCHED.is_dir():
        pytest.skip("the private corpus is not available")
    return [
        (name, plan, {item.item_id: item for item in pool})
        for name, plan, pool in review.real_day_plans()
        if "-desks" in name
    ]


def _frame(frame_id: str):
    return next(one for one in STYLE.frames if one.frame_id == frame_id)


def _closing_page(pages: list[Page]) -> Page:
    """The page that closes the edition: the one that carries the printer's mark.

    DK0455 and owner Q4 (23 Nov): More is the true last page and the mark and goodbye travel
    to its foot. The old pin used `pages[-1]`, then the fit record; neither names the ending
    once the mark moves. The mark does, so the pin follows it and stays honest when there is
    no More (the mark then stays on the end panel).
    """
    for page in reversed(pages):
        if any(p.alt == END_MARK for p in page.primitives):
            return page
    for page in reversed(pages):
        if any(move.code.startswith("fit.end_panel") for move in page.fit):
            return page
    return pages[-1]


def _ink_spans(page: Page) -> list[tuple[int, int]]:
    """The page's printed spans down the page, merged: one span is one block of ink."""
    spans: list[tuple[int, int]] = []
    for primitive in page.primitives:
        if primitive.role == "folio":
            continue
        top, bottom = primitive.y_px, primitive.y_px + primitive.h_px
        if bottom <= top:
            continue
        spans.append((top, bottom))
    spans.sort()
    merged: list[tuple[int, int]] = []
    for top, bottom in spans:
        if merged and top <= merged[-1][1]:
            merged[-1] = (merged[-1][0], max(merged[-1][1], bottom))
        else:
            merged.append((top, bottom))
    return merged


def _gaps(page: Page) -> list[int]:
    """The empty bands between one block of ink and the next, inside the page's flow."""
    spans = _ink_spans(page)
    return [spans[index][0] - spans[index - 1][1] for index in range(1, len(spans))]


def _texts(page: Page) -> str:
    return " ".join(
        " ".join(line.text for line in primitive.lines)
        for primitive in page.primitives
        if primitive.type == "text" and primitive.lines
    )


@pytest.mark.parametrize("frame_id", ["a4", "phone"])
def test_a_quiet_contents_has_no_unmeasured_hole_and_states_its_day(frame_id: str) -> None:
    """A quiet page's gaps are fixed, or one field is stated; the page says what day it is."""
    frame = _frame(frame_id)
    budget = 3 * frame.line_px
    failures: list[str] = []
    for name, plan, by_id in _days():
        if name not in QUIET:
            continue
        pages = contents_pages(STYLE, plan, by_id, CUTS, frame, refs={})
        if len(pages) != 1:
            failures.append(f"{name}/{frame_id}: {len(pages)} pages")
            continue
        page = pages[0]
        stated = [
            move.params.get("field_px")
            for move in page.fit
            if move.code == "fit.contents_quiet_field"
        ]
        holes = [gap for gap in _gaps(page) if gap > budget]
        if holes and (len(stated) != 1 or holes != stated):
            failures.append(f"{name}/{frame_id}: holes {holes}, stated {stated}")
        head = _texts(page)
        if "1 desk" not in head:
            failures.append(f"{name}/{frame_id}: no shape in the head")
        if "quiet today" not in head:
            failures.append(f"{name}/{frame_id}: no quiet note")
    assert not failures, failures


@pytest.mark.parametrize("frame_id", ["a4", "phone"])
def test_the_end_mark_stands_at_the_page_s_foot_with_its_field_stated(frame_id: str) -> None:
    """The close is a ritual at the page's foot: the field above the mark is measured."""
    frame = _frame(frame_id)
    failures: list[str] = []
    for name, plan, by_id in _days():
        if name != HEAVY:
            continue
        composed = compose(style=STYLE, plan=plan, facts=by_id, frame_id=frame_id)
        last = _closing_page(composed.pages)  # DK0455: More is now the last page
        # The close uses the foot of the page it prints on. A panel too tall for the last
        # body page takes its own back cover, whose inset has a different foot.
        box = inset(STYLE, frame, "back-cover" if last.role == "back-cover" else "body")
        if last.role == "back-cover":
            assert any(move.code == "fit.end_panel_takes_its_own_page" for move in last.fit)
        mark = next(primitive for primitive in last.primitives if primitive.alt == END_MARK)
        air = box.bottom_px - (mark.y_px + mark.h_px)
        if not 40 <= air <= 96:
            failures.append(f"{name}/{frame_id}: mark air {air}px")
        field = [move.params.get("field_px") for move in last.fit if move.code == "fit.end_field"]
        if len(field) != 1 or not field[0]:
            failures.append(f"{name}/{frame_id}: field {field}")
    assert not failures, failures


def _goodbye_words(schedule, now):
    from app.curated.flow.furniture.end import goodbye_words

    return goodbye_words(schedule, now)


def test_the_goodbye_composes_from_the_paper_s_own_schedule() -> None:
    """The closing sentence is the paper's data: the next day, and the opening time."""
    now = datetime(2026, 11, 15, 12, 0, tzinfo=UTC)  # a Sunday noon, UTC
    weekday = {"schema": 1, "days": [1, 2, 3, 4, 5], "time": "07:00", "timezone": "Europe/London"}
    assert _goodbye_words(weekday, now) == "See you Monday. The desks open at seven."
    half_hour = {**weekday, "time": "06:30"}
    assert _goodbye_words(half_hour, now) == "See you Monday. The desks open at 06:30."
    # An afternoon opening has no word the paper could print; it states its clock time.
    afternoon = {**weekday, "time": "13:00"}
    assert _goodbye_words(afternoon, now) == "See you Monday. The desks open at 13:00."
    monday = datetime(2026, 11, 16, 5, 0, tzinfo=UTC)  # before Monday's slot
    assert _goodbye_words(weekday, monday).startswith("See you Monday.")


def test_the_goodbye_shrinks_to_what_is_true_when_a_fact_is_missing() -> None:
    """No schedule, or a malformed one: the page says nothing rather than something false."""
    now = datetime(2026, 11, 15, 12, 0, tzinfo=UTC)
    assert _goodbye_words(None, now) == ""
    assert _goodbye_words({"time": "07:00"}, now) == ""
    assert _goodbye_words({"days": [1], "time": "nope", "timezone": "Europe/London"}, now) == ""


def test_the_station_composes_the_close_from_its_stated_schedule() -> None:
    """The review station prints the ritual too: its close composes from a stated schedule.

    A captured day carries no paper profile, so the station states the cadence itself and
    composes the goodbye the same way the service composes a real paper's. Before this the
    station's close was the bare mark and the sentence existed only in tests (Luna, r9).
    """
    from app.curated.probes import review

    if not review.CORPUS.is_dir() and not review.REFETCHED.is_dir():
        pytest.skip("the private corpus is not available")
    for _name, plan, by_id in _days():
        if _name != HEAVY:
            continue
        # The live day is a Monday, and the station composes past its own opening, so the
        # close states the next weekday the schedule keeps and its own 06:30 clock.
        assert review._station_goodbye(plan) == "See you Tuesday. The desks open at 06:30."
        frame = review._frame_bundle(STYLE, plan, by_id, CUTS, "a4")
        assert frame["plan"] is not None, frame["refusal"]
        # DK0455 + owner Q4: the mark is on More, the true last page.
        last = next(
            page
            for page in reversed(frame["plan"]["pages"])
            if any(one.get("alt") == END_MARK for one in page.get("primitives", []))
        )
        said = [
            " ".join(line["text"] for line in one["lines"])
            for one in last["primitives"]
            if one["type"] == "text" and one.get("lines")
        ]
        assert any("See you Tuesday." in one for one in said), said
        assert any("The desks open at 06:30." in one for one in said), said


@pytest.mark.parametrize("frame_id", ["a4", "phone"])
def test_the_end_page_prints_the_goodbye_above_the_mark_with_its_field(frame_id: str) -> None:
    """The close: the sentence, breathing room, the mark, then the paper's name and number."""
    from app.curated.flow.furniture.end import END_MARK_GAP_PX

    frame = _frame(frame_id)
    sentence = "See you Monday. The desks open at seven."
    for name, plan, by_id in _days():
        if name != HEAVY:
            continue
        composed = compose(style=STYLE, plan=plan, facts=by_id, frame_id=frame_id, goodbye=sentence)
        last = _closing_page(composed.pages)  # DK0455: More is now the last page
        box = inset(STYLE, frame, "back-cover" if last.role == "back-cover" else "body")
        words = [
            (primitive, " ".join(line.text for line in primitive.lines))
            for primitive in last.primitives
            if primitive.type == "text" and primitive.lines
        ]
        good = next((one for one, text in words if text.strip() == sentence), None)
        mark = next((p for p in last.primitives if p.alt == END_MARK), None)
        assert good is not None, [text for _one, text in words]
        assert mark is not None
        assert good.y_px < mark.y_px, "the sentence looks forward, above the mark"
        below = mark.y_px - (good.y_px + good.h_px)
        assert below >= END_MARK_GAP_PX, below
        field = [move.params.get("field_px") for move in last.fit if move.code == "fit.end_field"]
        assert len(field) == 1 and isinstance(field[0], int), field
        assert field[0] >= END_MARK_GAP_PX, field
        air = box.bottom_px - (mark.y_px + mark.h_px)
        if frame_id == "a4":
            assert field[0] >= 3 * frame.line_px, field
            assert 40 <= air <= 96, air
        else:
            # The phone's last page is full: the close keeps its breathing room and the mark
            # still stands inside the box, but the page cannot afford the a4 foot margin.
            assert 0 <= air <= 96, air


@pytest.mark.parametrize("frame_id", ["a4", "phone"])
def test_the_end_page_prints_no_goodbye_when_the_schedule_is_silent(frame_id: str) -> None:
    """A paper with no schedule prints no forward sentence: the mark still closes it."""
    for name, plan, by_id in _days():
        if name != HEAVY:
            continue
        # DK0455: More is now the last page; the close is the page that states the mark.
        last = _closing_page(compose(style=STYLE, plan=plan, facts=by_id, frame_id=frame_id).pages)
        texts = " ".join(
            " ".join(line.text for line in primitive.lines)
            for primitive in last.primitives
            if primitive.type == "text" and primitive.lines
        )
        assert "See you" not in texts and "desks open" not in texts
        assert any(p.alt == END_MARK for p in last.primitives)
