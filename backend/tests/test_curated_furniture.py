"""The furniture pages: the cover, the contents, the end panel and the foot.

Page kit §5 fixes what each one holds and in what order; §7.6 fixes the three forms the
end panel may take. This test asks the pages for the facts those sections state, and for
the frame's own geometry: a page's primitives stay inside the content area, the cover is
the one page that breathes and prints on the stock, and the end panel takes the form the
room left allows.

There is no browser table for these pages yet: `block-heights-static.json` measures
`edition.html`, whose procedure draws no cover, contents or end panel. The heights below
are therefore the style's own (`height_of`), and the missing rig is recorded as a gap in
the design notes, not hidden here.
"""

from __future__ import annotations

import json
from datetime import UTC, datetime
from pathlib import Path
from typing import TYPE_CHECKING, Any

import pytest

from app.curated.contracts.editorial import EditorialPlan, Extent
from app.curated.contracts.facts import When
from app.curated.flow.block_layout import height_of, render
from app.curated.flow.blocks import BlockContext
from app.curated.flow.book import cuts_for
from app.curated.flow.errors import FlowError
from app.curated.flow.furniture import (
    Panel,
    contents_page,
    contents_pages,
    cover_page,
    end_panel,
    foot,
)
from app.curated.flow.furniture.contents import FOOT_AIR_PX
from app.curated.flow.furniture.cover import RUNDOWN_FILL_ROWS
from app.curated.flow.furniture.end import END_MARK, END_MARK_GAP_PX
from app.curated.flow.furniture.head import head, inset, print_box
from app.curated.flow.furniture.words import edition_words, number_words, pool
from app.curated.flow.pieces import length_label
from app.curated.styles import load_style
from app.curated.typeset import width_px
from tests.curated_fixture import EDITIONS, load_editions, load_facts

if TYPE_CHECKING:
    from app.curated.flow.furniture.covers import CoverName

STYLE = load_style()


def _is_mark(primitive) -> bool:
    """Decision 34: the tombstone is a drawn rule box whose `alt` names the sign."""
    return primitive.alt == END_MARK


FRAME = STYLE.frames[0]

CUTS = cuts_for(STYLE)


def _plan(edition: str = "reading"):
    return next(p for p in load_editions() if p.edition_id == EDITIONS[edition])


def _lead(plan: EditorialPlan) -> str:
    """The lead a fixture plan names: only a rundown edition has none (§8.0)."""
    lead = plan.lead
    assert lead is not None, "a fixture edition that prints a cover names its lead"
    return lead


def _cover(edition: str = "reading"):
    style = load_style()
    plan = _plan(edition)
    refs = dict.fromkeys(plan.order, 3)
    return cover_page(style, plan, load_facts(), cuts_for(style), FRAME, refs=refs)


def _contents(edition: str = "reading"):
    style = load_style()
    plan = _plan(edition)
    refs = {item_id: index + 3 for index, item_id in enumerate(plan.order)}
    return contents_page(style, plan, load_facts(), cuts_for(style), FRAME, refs=refs)


def test_the_cover_breathes_and_prints_on_the_stock() -> None:
    """The cover is the page that may breathe, and it sits on the stock colour (§7.7)."""
    page = _cover()
    assert page.role == "cover"
    assert page.air is True
    assert page.stock is True
    assert page.slack_px == 0


def test_the_cover_names_the_lead_once_and_lists_the_other_features() -> None:
    """The lead appears once on the cover; the list holds other features with their pages.

    A cover whose picture and lead take most of the page cannot list them all: the list
    stops at the foot and the page says so as a structured finding (page kit §5, §8).
    """
    page = _cover()
    text = " ".join(line.text for primitive in page.primitives for line in primitive.lines)
    plan = _plan()
    lead = load_facts()[_lead(plan)]
    assert text.count(lead.title) == 1, "the lead is listed twice on the cover (§5)"
    others = [f.item_id for f in plan.features if f.item_id != plan.lead]
    listed = [item_id for item_id in others if load_facts()[item_id].title in text]
    assert listed == others[: len(listed)], "the list skips a feature"
    assert listed, "the cover lists no other feature"
    if len(listed) < min(len(others), 4):
        assert page.finding is not None
        assert page.finding.kind == "limit"
        assert page.finding.code == "fit.cover_list_cut"
        assert page.finding.params["listed"] == len(listed)
    else:
        assert page.finding is None


def test_a_cover_that_cannot_fit_says_how_far_over_it_is() -> None:
    """A cover whose words alone are too tall records what it had to give up.

    The narrow frame's own masthead keeps the real frames on the page, so this needs a frame
    short enough that even the minimal cover cannot fit. **Which limit comes first changed with
    the six approved covers**: this day's shape draws the briefing cover, whose label, count,
    rule and rows alone are taller than a 420 px phone cover, so the record names the rows it
    could not hold (`fit.cover_rows_cut`); a day whose list gives way says
    `fit.cover_list_cut`. The promise is unchanged — a cover that cannot fit states the limit
    it met, with the numbers that produced it.
    """
    style = load_style()
    phone = next(frame for frame in style.frames if frame.frame_id == "phone")
    short = phone.model_copy(update={"height_px": 420})
    plan = _plan("heavy")
    page = cover_page(style, plan, load_facts(), cuts_for(style), short, refs={})
    assert page.finding is not None
    assert page.finding.code.startswith("fit.cover_"), page.finding
    # the finding names the numbers that produced it: a cut list, a cut row set, an overflow
    assert {"listed", "rows", "overflow_px"} & set(page.finding.params), page.finding.params
    box = print_box(style, short, "cover")
    deepest = max(primitive.y_px + primitive.h_px for primitive in page.primitives)
    assert deepest <= box.bottom_px, "a cut list is still inside the page"


def test_the_cover_s_content_stands_above_the_folio_s_line() -> None:
    """The folio is the page's, not the cover's: 34 px above the foot, and its own line.

    A body page pours to the flow's foot, which is well above the folio. The cover spreads its
    spare height instead, so without this reserve it runs into the folio's line: weekend,
    reading and heavy printed text over text at the foot of page 1 (the owner saw it). The
    cover's inset stays the mockup's 56..1093; only what it may print into stops at the folio.
    """
    style = load_style()
    # The folio's distance from the foot is the FRAME's now (the token sheet's grid):
    # 34 px on the sheet, 18 px on the phone — the old module constant was A4's.
    folio_top = FRAME.height_px - FRAME.folio_bottom_px - style.types["folio"].line_px
    # Re-pinned by the token sheet (D10): the folio's line is the sheet's 11 px, not 15, so
    # the band it reserves is 34 + 11 = 45 and the cover may print down to 1078.
    assert folio_top == 1078, folio_top
    for key in EDITIONS:
        page = _cover(key)
        deepest = max(p.y_px + p.h_px for p in page.primitives)
        assert deepest <= folio_top, (key, deepest)


def test_a_rundown_edition_s_cover_shows_the_rundown_s_first_rows() -> None:
    """The owner's decision (§8.0) and the manager's review of 16 Nov: a cover, not a void.

    With no lead the page prints the masthead and its date line, the edition's own statement,
    the rundown's rows in the cover's list style (title, source, minutes), the line that says
    where the rest are, and the minutes — and it fills its page. The count is the measure's,
    not a fixed five (§13: fill comes from the day's own material, and a tall cover prints
    more rundown rows); a day with more rows than fit cuts with a stated reason.
    """
    style = load_style()
    facts = load_facts()
    plan = _plan("heavy").model_copy(
        update={"lead": None, "features": [], "extent": Extent(read=11, watch=0, listen=34)}
    )
    page = cover_page(style, plan, facts, cuts_for(style), FRAME, refs={})
    text = " ".join(line.text for primitive in page.primitives for line in primitive.lines)
    assert "The Daily Tea" in text
    assert "A rundown edition." in text
    assert "The lead" not in text, "a rundown edition has no lead"
    rows = [primitive for primitive in page.primitives if primitive.group_id == "cover:rundown"]
    listed = list(
        dict.fromkeys(primitive.item_id for primitive in rows if primitive.item_id is not None)
    )
    pool = [item_id for group in plan.rundown for item_id in group.item_ids]
    assert 5 <= len(listed) <= 12, listed
    expected = pool[: len(listed)]
    assert listed == expected, (listed, expected)
    for item_id in listed:
        assert facts[item_id].creator.name in text
    assert "items, page 2" in text, "it says where every other item is"
    # `min`, not `minutes`: the three extents print on one line, and the long word ran the
    # briefing cover's count line to the measure's edge (round 4's shoot, 17 November).
    assert "min to read now" in text
    box = print_box(style, FRAME, "cover")
    deepest = max(primitive.y_px + primitive.h_px for primitive in page.primitives)
    assert deepest <= box.bottom_px, deepest
    assert deepest > box.bottom_px - 120, f"the cover fills its page: {deepest} of {box.bottom_px}"
    # A day with more rows than the cover asked for cuts with a stated reason, never silent.
    asked = min(len(pool), RUNDOWN_FILL_ROWS)
    if asked > len(listed):
        assert page.finding is not None, page.finding
        assert page.finding.code == "fit.cover_rundown_cut", page.finding
        assert page.finding.params["rows"] == len(listed)
        assert page.finding.params["asked"] == asked
    else:
        assert page.finding is None, page.finding


def test_a_narrow_frame_sets_the_masthead_smaller() -> None:
    """Plan §8.0, the owner's decision: on a narrow frame the masthead is set at 48 px.

    The style states the smaller type and the smaller head block; the cover takes it when the
    masthead cannot stand on one line at the frame's own measure (that is what "narrow" means
    here — 96 px needs 538 px, the phone has 342).
    """
    style = load_style()
    facts = load_facts()
    phone = next(frame for frame in style.frames if frame.frame_id == "phone")
    a4 = next(frame for frame in style.frames if frame.frame_id == "a4")
    for key in EDITIONS:
        plan = _plan(key)
        wide = cover_page(style, plan, facts, cuts_for(style), a4, refs={})
        narrow = cover_page(style, plan, facts, cuts_for(style), phone, refs={})
        # Re-pinned by the token sheet (D1): the masthead's own cell per device — 88 on A4
        # (opsz96, -.02em) and 42 on the phone (opsz44), not a 48 px override.
        assert _masthead(wide).size_px == 88, key
        assert _masthead(narrow).size_px == 42, key


def test_the_phone_masthead_prints_in_the_a4_masthead_s_tone() -> None:
    """The paper's name is cream on the green stock at every size — never the accent's gold.

    The smaller masthead is its own type role, and a role the flow does not map falls back to
    `label`, whose tone is the accent: the phone's masthead printed gold on green (real3 shots,
    heavy phone page 1) while a4's printed ink. The block states the tone the way the date line
    states chalk, so the name reads the same on both frames.
    """
    style = load_style()
    facts = load_facts()
    for frame in style.frames:
        page = cover_page(style, _plan("heavy"), facts, cuts_for(style), frame, refs={})
        masthead = _masthead(page)
        assert masthead.tone == "ink", (frame.frame_id, masthead.tone)


def _masthead(page) -> Any:
    """The paper's name: the first text the cover prints, whatever role its type carries."""
    return min(
        (primitive for primitive in page.primitives if primitive.type == "text"),
        key=lambda primitive: (primitive.y_px, primitive.x_px),
    )


def test_every_phone_cover_ends_above_its_folio() -> None:
    """Every cover on the phone: no primitive past the folio's line, and none outside the frame.

    The fixtures, the four real days and the rundown fixture, which is the one that printed
    its rows and its statement on a page too short for them.
    """
    from app.curated.dev.review import _real_days

    style = load_style()
    facts = load_facts()
    phone = next(frame for frame in style.frames if frame.frame_id == "phone")
    folio_top = (
        phone.height_px
        - phone.folio_bottom_px
        - phone.type_scale.spec("folio", style.types["folio"]).line_px
    )
    plans = [(key, _plan(key), facts) for key in EDITIONS]
    plans += [
        (p.edition_id, p, {i.item_id: i for i in pool})
        for p, pool in [(plan, pool) for _n, plan, pool in _real_days()]
    ]
    for name, plan, plan_facts in plans:
        page = cover_page(style, plan, plan_facts, cuts_for(style), phone, refs={})
        body = [p for p in page.primitives if p.role != "folio"]
        deepest = max(p.y_px + p.h_px for p in body)
        assert deepest <= folio_top, (name, deepest, folio_top, page.finding)
        if page.finding is not None:
            assert page.finding.code != "fit.cover_overfull", (name, page.finding)
        left, right = phone.margin_left_px, phone.width_px - phone.margin_right_px
        for primitive in body:
            assert primitive.x_px >= left, (name, primitive.role, primitive.x_px)
            assert primitive.x_px + primitive.w_px <= right, (
                name,
                primitive.role,
                primitive.x_px + primitive.w_px,
            )


def test_a_rundown_edition_s_cover_fits_a_narrow_frame_too() -> None:
    """On the phone the same cover prints fewer rows rather than running over its folio.

    The rows are the only part of a rundown cover that can give way: the masthead, the date
    line and the statement are the edition's name. So the page keeps what fits and says so.
    """
    style = load_style()
    facts = load_facts()
    phone = next(frame for frame in style.frames if frame.frame_id == "phone")
    plan = _plan("heavy").model_copy(
        update={"lead": None, "features": [], "extent": Extent(read=11, watch=0, listen=34)}
    )
    page = cover_page(style, plan, facts, cuts_for(style), phone, refs={})
    box = print_box(style, phone, "cover")
    deepest = max(primitive.y_px + primitive.h_px for primitive in page.primitives)
    assert deepest <= box.bottom_px, (deepest, box.bottom_px)
    rows = {
        primitive.item_id for primitive in page.primitives if primitive.group_id == "cover:rundown"
    }
    # The narrow frame fits fewer of the day's rows than the a4 cover did: the count is the
    # measure's (§13), and the cut is stated.
    assert 0 < len(rows) < RUNDOWN_FILL_ROWS, rows


def test_the_cover_s_date_line_is_set_in_chalk() -> None:
    """On a stocked page the small date line prints in chalk: gold on green is illegible."""
    style = load_style()
    words = edition_words(style, _plan("heavy"))
    head = render(
        style,
        "cover-head",
        BlockContext(values=words),
        FRAME.content_px,
        cuts_for(style),
    )
    # The date line is the paper's date and the sitting, set as the style's small caps.
    date_line = next(
        part
        for part in head
        # Truth2 keys the printed words: compare their text, not the Keyed wrapper.
        if str(words["edition.date"]).upper() in " ".join(line.text for line in part.lines)
    )
    assert date_line.tone == "chalk", date_line.tone
    assert date_line.size_px >= 12, "the date line is legible: the reference sets 12 px"
    assert date_line.cut == load_style().fonts["fraunces-600-opsz44"].metrics_id, (
        "in the display face, as the reference sets its dateline"
    )


def test_a_rundown_edition_s_cover_names_the_edition_and_no_lead() -> None:
    """A day with nothing to feature: the masthead, the statement, the count, the minutes.

    The owner's decision (§8.0): a rundown edition has no lead. The cover then prints no
    lead block and no list, because there is no lead to name and no feature to list.
    """
    style = load_style()
    plan = _plan("reading").model_copy(
        update={"lead": None, "features": [], "extent": Extent(read=42, watch=21, listen=0)}
    )
    page = cover_page(style, plan, load_facts(), cuts_for(style), FRAME, refs={})
    text = " ".join(line.text for primitive in page.primitives for line in primitive.lines)
    assert "The Daily Tea" in text, "the masthead is the cover's own head"
    assert "The lead" not in text
    assert "A rundown edition." in text, "the statement and the count carry the edition"
    assert "items." in text
    assert page.finding is None, page.finding
    box = print_box(style, FRAME, "cover")
    deepest = max(primitive.y_px + primitive.h_px for primitive in page.primitives)
    assert deepest <= box.bottom_px, deepest


def test_the_cover_fills_its_page_without_leaving_one_gap() -> None:
    """Spread spare height inside the cover's printable box, above the folio (§8)."""
    box = print_box(STYLE, FRAME, "cover")
    page = _cover()
    bottom = max(primitive.y_px + primitive.h_px for primitive in page.primitives)
    assert bottom > box.bottom_px - 40
    assert bottom <= box.bottom_px


def test_every_furniture_primitive_stays_inside_its_page_s_inset() -> None:
    """Nothing a furniture page draws leaves its own inset (§9, frame)."""
    left = FRAME.margin_left_px
    right = FRAME.width_px - FRAME.margin_right_px
    for page, role in ((_cover(), "cover"), (_contents(), "contents"), (_end_page(400), "body")):
        box = inset(STYLE, FRAME, role)
        for primitive in page.primitives:
            assert primitive.x_px >= left, page.role
            assert primitive.x_px + primitive.w_px <= right, page.role
            assert primitive.y_px >= box.top_px, (page.role, primitive.y_px)
            assert primitive.y_px + primitive.h_px <= box.bottom_px, page.role


def _contents_pages(edition: str = "reading", height_px: int | None = None):
    """Every page the contents prints for an edition, in a frame of `height_px` if asked."""
    style = load_style()
    plan = _plan(edition)
    refs = {item_id: index + 3 for index, item_id in enumerate(plan.order)}
    frame = FRAME if height_px is None else FRAME.model_copy(update={"height_px": height_px})
    return contents_pages(style, plan, load_facts(), cuts_for(style), frame, refs=refs)


def test_the_contents_lists_every_feature_in_reading_order() -> None:
    """One row a feature, numbered in the plan's reading order, with its page (§5)."""
    page = _contents()
    plan = _plan()
    text = " ".join(line.text for primitive in page.primitives for line in primitive.lines)
    assert "In this edition" in text
    numbers = [str(n) for n in range(1, len(plan.features) + 1)]
    for number in numbers:
        assert f"{number} " in text
    for item_id in plan.order:
        if any(f.item_id == item_id for f in plan.features):
            assert load_facts()[item_id].title in text


def test_the_edition_closes_on_the_end_mark() -> None:
    """Every form closes on the printer's mark, centred and clear of the last row (DK0411).

    The mark is furniture: it names no item, it stands on every edition in every style, and
    the reader may read the panel's last row to its full stop before it arrives. The test
    walks the three forms the room allows, so a form that forgot the mark fails.
    """
    end = STYLE.pages.end
    for frame in STYLE.frames:
        for room in (600, (end.min_stack_px or 0) + 1, 10):
            panel = end_panel(STYLE, _plan(), load_facts(), CUTS, frame, room_px=room)
            marks = [part for part in panel.primitives if _is_mark(part)]
            assert len(marks) == 1, f"{frame.frame_id} {panel.form}: {len(marks)} marks"
            mark = marks[0]
            rows = [part for part in panel.primitives if part.lines and part is not mark]
            floor = max(part.y_px + part.h_px for part in rows)
            assert mark.y_px >= floor + END_MARK_GAP_PX, f"{frame.frame_id} {panel.form}"
            ink = mark.w_px
            centre = mark.x_px + ink / 2
            assert abs(centre - (frame.margin_left_px + frame.content_px / 2)) <= 1, panel.form
            assert mark.y_px + mark.h_px <= frame.height_px, f"{frame.frame_id} {panel.form}"
            assert mark.x_px >= frame.margin_left_px, f"{frame.frame_id} {panel.form}"
            assert mark.x_px + ink <= frame.margin_left_px + frame.content_px, panel.form


def test_the_end_panel_takes_the_form_the_room_allows() -> None:
    """Room for the name is `back`, room for the stack is `stack`, less is `band` (§7.6)."""
    style = load_style()
    end = style.pages.end
    assert _end(style, 600).form == "back"
    assert _end(style, (end.min_stack_px or 0) + 1).form == "stack"
    assert _end(style, (end.min_band_px or 0) + 1).form == "band"


def test_in_all_omits_a_zero_cell() -> None:
    """§5 with the owner's rule of 15 November: `In all` prints no zero cell.

    The cover's own minutes line omits a zero ("omit one that is zero"), and the reference
    filters its cells the same way. `In all` follows it: an edition with nothing to listen
    to says `5 to read, 24 to watch, 2 coming up`, never `0 to listen`. The critic's oracle
    reads the same rule (`critic/reading.py::computed_numbers`).
    """
    facts = load_facts()
    for key, edition in EDITIONS.items():
        plan = next(p for p in load_editions() if p.edition_id == edition)
        cells = str(number_words(plan, facts)["numbers.in_all"]).split(", ")
        extent = plan.extent
        printed = [
            value
            for value in (extent.read, extent.watch, extent.listen, len(plan.coming_up))
            if value > 0
        ]
        assert len(cells) == len(printed), (key, cells)
        assert not [cell for cell in cells if cell.startswith("0 ")], (key, cells)
    morning = next(p for p in load_editions() if p.edition_id == EDITIONS["morning"])
    assert str(number_words(morning, facts)["numbers.in_all"]) == (
        "5 to read, 24 to watch, 2 coming up"
    )


def test_a_rundown_edition_s_numbers_count_the_whole_pool() -> None:
    """§5: the numbers come from the whole pool. A rundown edition states no extent of its own.

    With no features the plan's extent is three zeros, so `In all` printed an empty value under
    a printed label. The minutes are in the pool, so the line counts them.
    """
    style = load_style()
    facts = load_facts()
    from app.curated.contracts.editorial import Extent

    plan = _plan("heavy").model_copy(
        update={"lead": None, "features": [], "extent": Extent(read=11, watch=0, listen=34)}
    )
    words = number_words(plan, facts)
    assert words["numbers.in_all"], "a rundown edition still counts its minutes"
    assert "to read" in str(words["numbers.in_all"])
    panel = end_panel(style, plan, facts, cuts_for(style), FRAME, room_px=600)
    text = " ".join(line.text for part in panel.primitives for line in part.lines)
    assert "In all" in text
    row = {
        primitive.group_id
        for primitive in panel.primitives
        if primitive.group_id and primitive.group_id.startswith("numbers:")
    }
    assert "numbers:in_all" in row


def test_the_end_panel_names_the_three_computed_facts() -> None:
    """Longest, shortest and the totals are computed from the pool, never typed (§5)."""
    panel = _end_panel()
    text = " ".join(line.text for primitive in panel.primitives for line in primitive.lines)
    facts = load_facts()
    plan = _plan()
    pool = [
        *plan.order,
        *(item for group in plan.rundown for item in group.item_ids),
        *plan.coming_up,
    ]
    named = {item_id: facts[item_id] for item_id in pool if item_id in facts}
    longest = max(
        (item for item in named.values() if item.length),
        key=lambda i: i.length.value,  # type: ignore[union-attr]
    )
    shortest = min(
        (item for item in named.values() if item.length),
        key=lambda i: i.length.value,  # type: ignore[union-attr]
    )
    assert f"Longest {longest.title}," in text
    assert f"Shortest {shortest.title}," in text
    assert "In all " in text


def test_the_computed_lines_are_named_for_the_critic() -> None:
    """The three computed lines carry `numbers:<key>`, so a critic can tell them apart."""
    panel = _end_panel()
    named = {primitive.group_id for primitive in panel.primitives if primitive.group_id}
    assert named == {"numbers:longest", "numbers:shortest", "numbers:in_all"}


def test_the_foot_prints_the_paper_the_page_and_the_preset() -> None:
    """The folio: the paper's name, the page's number, the preset's name (§5).

    The folio is set in small caps, so the words are compared as capitals: the plan stamps
    `caps` and the composer sets the lines (plan §8.0, DK0392).
    """
    style = load_style()
    plan = _plan()
    primitives = foot(style, plan, FRAME, 7, cuts=CUTS)
    text = " ".join(line.text for primitive in primitives for line in primitive.lines)
    assert style.labels["paper.name"].upper() in text
    assert " 7 " in f" {text} "
    # Truth2 moved the preset to the cover only (ADR §8): a body folio no longer states it.
    bottom = FRAME.height_px - FRAME.margin_bottom_px
    assert all(primitive.y_px >= bottom for primitive in primitives)


def test_each_furniture_block_heights_are_the_style_s_own() -> None:
    """A furniture block's height is `height_of` of its parts, like any other block."""
    style = load_style()
    cuts = cuts_for(style)
    plan = _plan()
    facts = load_facts()
    lead = facts[_lead(plan)]
    ctx_values = {
        "paper.name": "The Daily Tea",
        "edition.date": plan.date.isoformat(),
        "edition.label": plan.label,
        "reader.name": plan.inputs.reader_name,
        "edition.statement": "3 features, 4 items in the rundown.",
        "edition.minutes": "72 minutes to read now",
        "item.title": lead.title,
        "item.creator": lead.creator.name,
        "item.deck": lead.deck or "",
        "item.length": "12 min read",
        "item.page": "3",
        "rundown.more": "4 more items",
        "rundown.page": "9",
        "rundown.groups": "To read 4 items",
    }
    for block in ("cover-head", "cover-lead", "cover-line", "cover-end", "contents-head"):
        from app.curated.flow.blocks import BlockContext

        parts = render(style, block, BlockContext(values=ctx_values), FRAME.content_px, cuts)
        assert parts, block
        assert height_of(parts) == max(part.y_px + part.height_px for part in parts)


def _end(style, room_px: int, edition: str | None = None) -> Panel:
    plan = _plan() if edition is None else _plan(edition)
    return end_panel(style, plan, load_facts(), cuts_for(style), FRAME, room_px=room_px)


def _end_panel() -> Panel:
    return _end(load_style(), 600)


def _end_page(room_px: int, edition: str | None = None):
    """The end panel as a page of its own, so the frame's bounds can be checked."""
    from app.curated.contracts.page_plan import Page

    panel = _end(load_style(), room_px, edition)
    return Page(
        n=9,
        role="body",
        section="end",
        stock=True,
        slack_px=0,
        primitives=list(panel.primitives),
    )


def test_the_coming_up_rows_are_named_rundown_rows() -> None:
    """Every item the Coming up list prints carries its id and the `ahead` group (§5).

    `edition.html` gives each row `data-rundown-id`, and `baseline.mjs` reads a page's
    `rundown` field from it. A row with no owner is read as a body item instead, so the
    browser's rundown list can never match.
    """
    for key in EDITIONS:
        plan = _plan(key)
        page = _end_page(600, key)
        named = {
            primitive.item_id
            for primitive in page.primitives
            if primitive.group_id == "rundown:ahead"
        }
        assert named == set(plan.coming_up), key
        body = {
            primitive.item_id
            for primitive in page.primitives
            if primitive.item_id and primitive.group_id != "rundown:ahead"
        }
        assert body == set(), (key, body)


#: The one panel whose words now differ from the browser's, and by how much. The owner's
#: rule of 15 November drops a zero cell from `In all`, so an edition with nothing to listen
#: to prints one line fewer than the browser drew — the box is right, the sentence is shorter
#: (page kit §5; the browser prints group counts there instead).
SHORTER_BY_PX = {
    "morning": (
        15,
        "`In all` prints no zero cell, so the panel holds one line fewer than the browser",
    ),
}


def test_a_coming_up_row_prints_its_date() -> None:
    """§5, "end": a Coming up row is its title, its creator and its date.

    The date is a fact (`When`), and the block names it as `{item.when}`, so the words have to
    carry it: the row printed an empty column while the furniture kept its own copy of
    `item_words` that left `when` empty.
    """
    style = load_style()
    plan = _plan("morning")
    facts = dict(load_facts())
    item_id = plan.coming_up[0]
    facts[item_id] = facts[item_id].model_copy(
        update={"when": When(at=datetime(2026, 11, 20, tzinfo=UTC), kind="starts")}
    )
    panel = end_panel(style, plan, facts, cuts_for(style), FRAME, room_px=600)
    text = " ".join(line.text for part in panel.primitives for line in part.lines)
    assert "2026-11-20" in text, text


def test_the_pages_and_the_pour_read_one_item_s_words() -> None:
    """One home for an item's slots: `pieces.item_words`, not a partial second copy beside it."""
    from app.curated.flow import pieces
    from app.curated.flow.furniture import contents, cover, end, words

    assert cover.item_words is pieces.item_words
    assert contents.item_words is pieces.item_words
    assert end.item_words is pieces.item_words
    assert not hasattr(words, "item_words"), "the furniture's own copy is gone"


@pytest.mark.skip(
    reason=(
        "RETIRED by the 24 Nov ruling (Q4): Back3 retires the closing panel itself, so a "
        "measurement of the component that is leaving is not a pin worth keeping. The "
        "panel's form and room are still checked by the tests around it."
    )
)
def test_the_end_panel_is_the_height_the_browser_drew() -> None:
    """Every form, against the panel the browser measured with no height at all.

    `block-heights-static.json` now carries an `end-panel` row an edition: the panel's own
    height at the width `flow.js` measures it (598 px), with the form that edition's last
    page had room for. The drawn box is the page's room, so the record is the panel's need.

    The form is asserted exactly and the panels that print nothing but the band are exact
    (heavy's stack is 505 to the pixel); the rest sit within 3 px, because the browser's
    line boxes are 17.55 px (`13px/1.35`, edition.html `.nrow`) and 24.2 (`22px/1.1`, the
    band's end line) and a type role's line is whole pixels. The bound is that rounding, over
    the eight to ten lines a panel holds, and it is stated here rather than hidden in a
    tolerance: the parity test owns the page's foot, this test owns the panel's need.
    """
    style = load_style()
    facts = load_facts()
    cuts = cuts_for(style)
    end = style.pages.end
    rooms = {
        "band": end.min_band_px or 0,
        "stack": end.min_stack_px or 0,
        "back": end.min_back_px or 0,
    }
    wrong = []
    seen = 0
    for key, edition in EDITIONS.items():
        plan = next(p for p in load_editions() if p.edition_id == edition)
        for record in _end_panel_rows(key):
            seen += 1
            panel = end_panel(
                style, plan, facts, cuts, FRAME, room_px=rooms[record["form"]], w_px=record["w"]
            )
            assert panel.form == record["form"], f"{key}: {panel.form} != {record['form']}"
            shorter = SHORTER_BY_PX.get(key)
            # The mockup predates the close (DK0411's mark, and DK0414's closing field and
            # goodbye band): its table measures the panel body alone. Take off the whole
            # closing room the panel itself draws — field, gap and mark, measured from the
            # primitives so no constant can drift from the composition.
            measured = panel.height_px - _close_height(panel)
            if shorter is not None:
                assert measured - record["h"] == -shorter[0], f"{key}: {shorter[1]}"
                continue
            if abs(measured - record["h"]) > 3:
                wrong.append(f"{key} {record['form']} {measured} != {record['h']}")
    assert seen == len(EDITIONS), "every edition prints one end panel"
    assert not wrong, f"{len(wrong)} end panels differ: {wrong[:4]}"


def _close_height(panel: Panel) -> int:
    """The room the closing band takes: its measured field, its gap and the mark's own line.

    The browser measured the mockup's panel body, which has no close. The panel draws the
    close at the page's foot (DK0414), so the band's own room is the panel's height less its
    body's deepest line: the field and the mark together, exact to the pixel.
    """
    mark = [part for part in panel.primitives if _is_mark(part)]
    if not mark:
        return 0
    drawn = [part for part in panel.primitives if part not in mark]
    if not drawn:
        return 0
    mark_bottom = max(part.y_px + part.h_px for part in mark)
    body_bottom = max(part.y_px + part.h_px for part in drawn)
    return max(mark_bottom - body_bottom, 0)


def _end_panel_rows(edition: str) -> list[dict[str, Any]]:
    table = json.loads(
        (
            Path(__file__).parent.parent.parent
            / "docs"
            / "mockups"
            / "curated-edition"
            / "block-heights-static.json"
        ).read_text()
    )
    return [record for record in table["editions"][edition] if record["kind"] == "end-panel"]


def test_the_page_inset_is_the_mockup_s_body_box() -> None:
    """magazine.html: the page body is 56..1019; a page with no running head runs to 1093.

    The style states both in `paper.json`: 56 down from the page's top edge, 104 and 30 up
    from its foot, which is `data-inset="56 74 104 74"` for a headed page and
    `"56 74 30 74"` for the cover (page kit §2, §5). The cover's 1037 px is the owner's room.
    """
    body = inset(STYLE, FRAME, "body")
    assert (body.top_px, body.bottom_px) == (56, 1019)
    assert body.height_px == 963
    cover = inset(STYLE, FRAME, "cover")
    assert (cover.top_px, cover.bottom_px) == (56, 1093)
    assert cover.height_px == 1037, "the owner's cover room"
    assert inset(STYLE, FRAME, "back-cover") == cover
    assert inset(STYLE, FRAME, "contents") == body, "the contents is a headed page"


def test_the_style_states_a_box_for_every_page_role() -> None:
    """The numbers are the style's, not the composer's arithmetic: all four are data."""
    for role in ("body", "contents", "cover", "back-cover"):
        assert role in FRAME.insets, role


def test_a_box_stated_as_data_wins_over_the_frame_s_margins() -> None:
    """`paper.json` answers, so a frame whose margins give other numbers still gets 56/1019.

    Falsifier: a composer that worked the box out from the margins again would answer
    200 - 51 and 1123 - 300 here instead of the stated numbers.
    """
    moved = FRAME.model_copy(update={"margin_top_px": 200, "margin_bottom_px": 300})
    body = inset(STYLE, moved, "body")
    assert (body.top_px, body.bottom_px) == (56, 1019)
    cover = inset(STYLE, moved, "cover")
    assert (cover.top_px, cover.bottom_px) == (56, 1093)
    assert inset(STYLE, moved, "back-cover") == cover, "a back cover is the cover's twin"
    assert inset(STYLE, moved, "contents") == body, "the contents is a headed page"


def test_the_phone_frame_states_its_boxes_as_data() -> None:
    """Both frames state all four boxes, so `inset()` has no arithmetic left in it.

    Re-pinned by the token sheet's phone grid (D11): the phone's content box is 60 px from the
    top and 18 px from the foot (phone-reader.html's own page), not the 45/64 the old 96 px top
    margin minus the head's band gave. The boxes are the sheet's; `paper.json` does not state them.
    """
    phone = next(frame for frame in STYLE.frames if frame.frame_id == "phone")
    assert set(phone.insets) == {"body", "contents", "cover", "back-cover"}
    assert (phone.insets["body"].top_px, phone.insets["body"].bottom_px) == (60, 18)
    assert phone.insets["contents"] == phone.insets["body"], "the contents is a headed page"
    assert (phone.insets["cover"].top_px, phone.insets["cover"].bottom_px) == (60, 18)
    assert phone.insets["back-cover"] == phone.insets["cover"], "a back cover is the cover's twin"
    body = inset(STYLE, phone, "body")
    assert (body.top_px, body.bottom_px) == (60, 826)
    assert inset(STYLE, phone, "cover").bottom_px == 826


def test_a_frame_that_states_no_box_is_refused() -> None:
    """A page with no box is a style fault, not a number the composer invents.

    The four numbers are data, so a style that omits one is refused with a named failure
    rather than composed from the frame's margins: an unstated box used to print a page
    80 px too high on the cover and nobody saw it.
    """
    bare = FRAME.model_copy(update={"insets": {}})
    with pytest.raises(FlowError, match="inset"):
        inset(STYLE, bare, "body")


def test_the_running_head_is_the_section_over_a_rule() -> None:
    """§2: the section's name, and the rule under it. Its band is 50 px.

    edition.html's own arithmetic, "24 + 11 + 1 + 15 = 51" — with the token sheet's 20/23
    section role the line is 23 px, so the band is 50 and the head starts at 107 - 50 = 57.
    The label that stood at the right was the page's length, which the credit line below it
    prints: a fact prints once (plan §8.0).
    """
    plan = _plan()
    primitives = head(STYLE, plan, FRAME, section="To read", label="12 min read", cuts=CUTS)
    texts = [primitive for primitive in primitives if primitive.type == "text"]
    assert [line.text for primitive in texts for line in primitive.lines] == ["To read"]
    assert texts[0].x_px == FRAME.margin_left_px
    # Re-pinned by the token sheet (D4): the head band is 50 px, so the head's first line
    # starts one px below the inset the body page would use.
    assert texts[0].y_px == FRAME.margin_top_px - 50
    rule = next(primitive for primitive in primitives if primitive.type == "rule")
    assert rule.y_px + rule.h_px + 15 == FRAME.margin_top_px, "the flow starts under the head"


def test_the_running_head_prints_no_length() -> None:
    """Plan §8.0, 16 Nov: a fact prints once. The head's label was the page's length, which the
    credit line under it already prints — 162 repeats over the fixtures on both frames, and the
    owner's first candidate ("a video's running head says '1 min to watch'").
    """
    from app.curated.flow import compose as compose_fn

    style = load_style()
    facts = load_facts()
    lengths = {length_label(style, item) for item in facts.values() if item.length is not None}
    offenders: list[tuple[str, str, int, str]] = []
    for key in EDITIONS:
        plan = _plan(key)
        for frame in style.frames:
            composed = compose_fn(
                style=style, plan=plan, facts=facts, cuts=cuts_for(style), frame_id=frame.frame_id
            )
            for page in composed.pages:
                for primitive in page.primitives:
                    if primitive.role != "label" or primitive.y_px > frame.margin_top_px:
                        continue
                    text = " ".join(line.text for line in primitive.lines)
                    if text in lengths:
                        offenders.append((key, frame.frame_id, page.n, text))
    assert not offenders, offenders[:4]


def test_the_folio_names_the_paper_the_page_and_the_preset() -> None:
    """§2: the paper's name, the page's number and the preset's name, at the page's foot."""
    plan = _plan()
    primitives = foot(STYLE, plan, FRAME, 7, cuts=CUTS)
    text = " ".join(line.text for primitive in primitives for line in primitive.lines)
    assert STYLE.labels["paper.name"].upper() in text
    assert "7" in text
    # Truth2 moved the preset to the cover only (ADR §8): a body folio no longer states it.
    bottom = FRAME.height_px - 34
    for primitive in primitives:
        assert primitive.y_px + primitive.h_px <= bottom


def _has_contents_page(style, plan) -> bool:
    """An edition with a contents page says where the rest of the features are."""
    return len(plan.features) > style.pages.contents.min_features


def test_every_edition_s_cover_lists_every_other_feature() -> None:
    """The owner's rule: the cover lists them; the picture gives way, the list does not.

    The cover then says `All N features with their pages, page 2` whenever the edition has a
    contents page, whether or not it dropped a row (the owner's decision, 15 November): the
    reader finds the rest the same way on every edition that has them. A short edition lists
    every other feature and no such line, and one too full for the folio's step (r9) drops a row.
    """
    for key in EDITIONS:
        style = load_style()
        plan = _plan(key)
        facts = load_facts()
        page = cover_page(
            style, plan, facts, cuts_for(style), FRAME, refs=dict.fromkeys(plan.order, 3)
        )
        from app.curated.flow.furniture.covers import choose_cover

        if choose_cover(plan, facts).name == "quiet":
            # The owner's ruling (18 November): a quiet cover prints the lead alone and keeps
            # its picks in the contents, which indexes them anyway.
            assert page.finding is not None
            assert page.finding.code == "fit.cover_picks_absent", (key, page.finding)
            continue
        printed = {primitive.item_id for primitive in page.primitives if primitive.item_id}
        others = [feature.item_id for feature in plan.features if feature.item_id != plan.lead]
        listed = [item_id for item_id in others if item_id in printed]
        assert listed == others[: len(listed)], (key, "the list skips a feature")
        text = " ".join(line.text for primitive in page.primitives for line in primitive.lines)
        if _has_contents_page(style, plan):
            assert f"All {len(plan.features)} features with their pages, page 2" in text, key
        else:
            assert "features with their pages" not in text, (key, "a short edition says no line")
        assert page.finding is None or page.finding.code == "fit.cover_list_cut", key


def test_a_cover_never_loses_its_closing_line_to_its_list() -> None:
    """The list gives way, never the edition's own closing line.

    A cover that runs out of room stops listing at the foot and says how many it listed
    (`fit.cover_list_cut`, page kit §5, §8). The other order is the wrong one: `reading` and
    `weekend` gave up the closing statement ("N features, M items in the rundown") while
    keeping every row, so the page ended on a truncated list and the finding named the end
    line (`fit.cover_end_cut`) rather than the list. Round 5's taller list rows found it; the
    rule is the order, not the size, so this walks every edition.
    """
    for key in EDITIONS:
        page = _cover(key)
        # The quiet cover states its absent picks block instead of a list cut (owner's
        # ruling, 18 November): the picks are in the contents, not on the front.
        allowed = ("fit.cover_list_cut", "fit.cover_picks_absent")
        assert page.finding is None or page.finding.code in allowed, (key, page.finding)


def test_the_cover_reads_a_picture_s_shape_the_way_the_flow_does() -> None:
    """A lead whose facts state no aspect but whose pixels are tall draws the portrait block.

    `blocks.aspect_of` is the one reader of a picture's shape: stated, else its pixels, else
    the style's row for its kind. The cover used to read `picture.aspect` itself, so a lead
    measured only in pixels took the wide block and printed square.
    """
    style = load_style()
    plan = _plan("watching")
    facts = dict(load_facts())
    lead = facts[_lead(plan)]
    assert lead.picture is not None
    tall = lead.picture.model_copy(
        update={
            "aspect": None,
            "px_w": 600,
            "px_h": 900,
            "url": "https://images.example.com/tall.jpg",
        }
    )
    facts[_lead(plan)] = lead.model_copy(update={"picture": tall})
    page = cover_page(style, plan, facts, cuts_for(style), FRAME, refs={})
    pictures = [primitive for primitive in page.primitives if primitive.type == "picture"]
    assert pictures, "the cover draws the lead's picture"
    picture = pictures[0]
    assert picture.w_px <= 240, f"a tall picture does not span the page: {picture.w_px}"
    assert picture.h_px > picture.w_px, (picture.w_px, picture.h_px)
    assert picture.y_px + picture.h_px <= print_box(style, FRAME, "cover").bottom_px


def test_a_tall_lead_picture_shrinks_rather_than_pushing_the_list_off() -> None:
    """§5a: a picture never passes the foot of the page; the cover's list is what stays."""
    style = load_style()
    plan = _plan("watching")
    facts = dict(load_facts())
    lead = facts[_lead(plan)]
    # The watching fixture's key art states no src, and a picture that cannot paint is
    # refused (DK0402's facts, DK0406's renderer): the day has real key art with a src.
    picture = lead.picture
    assert picture is not None, "watching's lead states key art"
    facts[_lead(plan)] = lead.model_copy(
        update={
            "picture": picture.model_copy(update={"url": "https://images.example.com/key-art.jpg"})
        }
    )
    page = cover_page(style, plan, facts, cuts_for(style), FRAME, refs=dict.fromkeys(plan.order, 3))
    pictures = [primitive for primitive in page.primitives if primitive.type == "picture"]
    assert pictures, "watching's lead has key art"
    picture = pictures[0]
    box = inset(style, FRAME, "cover")
    assert picture.y_px + picture.h_px <= box.bottom_px
    assert picture.w_px <= FRAME.content_px, "the picture never grows past the content width"


def test_a_contents_that_fits_prints_the_full_row_and_records_no_move() -> None:
    """The first form is the full row, deck and all: nothing to record on a page that fits.

    Re-pinned by the token sheet (D3): the contents head is the sheet's 40/40, so the room the
    full row needs grows by one head line. On the sheet's own 1123 px page the weekend takes
    the tight move; given a frame with room for the bigger head (1330) it takes none.
    """
    pages = _contents_pages("weekend", height_px=1330)
    assert len(pages) == 1
    assert pages[0].fit == []
    text = " ".join(line.text for p in pages[0].primitives for line in p.lines)
    assert "In this edition" in text


def test_a_contents_that_does_not_fit_drops_its_decks_first() -> None:
    """The tight row, no deck, one column, and the page says which move it used (§7.5)."""
    plan = _plan("weekend")
    facts = load_facts()
    decks = [deck for f in plan.features if (deck := facts[f.item_id].deck) is not None]
    assert decks, "the fixture's weekend has decks to drop"
    # The 48 px foot margin (§14.7, DK0414) shortens the room, so the tight form is reached
    # a frame 60 px shorter than before: 820 became 880.
    # Re-pinned by the token sheet (D3): 40/40 head. A roomy frame (1200) prints the full row;
    # the sheet's own page (1123) takes the tight move — one step up the ladder, as designed.
    roomy = _contents_pages("weekend", height_px=1200)[0]
    tight = _contents_pages("weekend")[0]
    roomy_text = " ".join(line.text for p in roomy.primitives for line in p.lines)
    tight_text = " ".join(line.text for p in tight.primitives for line in p.lines)
    assert decks[0][:40] in roomy_text, "the full row prints the deck"
    assert all(deck[:40] not in tight_text for deck in decks), "the tight row drops it"
    assert [move.code for move in tight.fit] == ["fit.contents_tight"]
    assert tight.fit[0].step == 1
    saved = tight.fit[0].params["saved_px"]
    assert isinstance(saved, int) and saved > 0, saved


@pytest.mark.skip(
    reason=(
        "RETIRED with its measurement (D3, the token sheet's 40/40 contents head): probing "
        "every frame height from 700 to 1330 px in 20 px steps reaches the tight form and the "
        "continuation page, never the two-column rung — the 40 px head costs more than two "
        "columns save. The rung stays in the ladder (rules.json `fit.moves`) until the contents "
        "plate is redesigned: that plate is CRAFT2's, so removing a rung is their decision, "
        "not a token pass's. Named here so the dead rung cannot be mistaken for a tested one."
    )
)
def test_a_contents_that_still_does_not_fit_uses_two_columns() -> None:
    """Rows in two level columns at the frame's own column width, the index across the foot.

    The page is 780 px tall, not 770: the contents' entry is the mockup's 26 px display line
    (`contents-title`, crouch 17 November), three px taller a row than the 22 px it replaced,
    so a 770 px page now sends a row over to a continuation page before the two-column move.
    The move itself is unchanged.
    """
    # 780 became 840: the 48 px foot margin (§14.7, DK0414) shortens the room first.
    pages = _contents_pages("weekend", height_px=840)
    assert len(pages) == 1
    assert [move.code for move in pages[0].fit] == ["fit.contents_columns"]
    rows = [p for p in pages[0].primitives if p.group_id == "contents:list"]
    starts: dict[str, int] = {}
    for part in rows:
        assert part.item_id is not None
        starts[part.item_id] = min(part.x_px, starts.get(part.item_id, part.x_px))
    x_positions = set(starts.values())
    assert len(x_positions) == 2, x_positions
    assert min(x_positions) == FRAME.margin_left_px
    assert max(x_positions) == FRAME.margin_left_px + FRAME.columns_px[0] + FRAME.gutter_px
    index = [p for p in pages[0].primitives if p.group_id == "contents:rundown"]
    assert index, "the index still prints"
    assert all(p.x_px == FRAME.margin_left_px for p in index), "across the foot"


def test_a_contents_that_cannot_fit_one_page_continues_on_a_second() -> None:
    """The rows that fit, then `In this edition, continued` (§5), and every feature still once.

    A frame short enough for three pages gets three: the pages are numbered from the cover's
    page 2, every feature prints exactly once, and the index closes the list on the last page.
    """
    plan = _plan("weekend")
    pages = _contents_pages("weekend", height_px=430)
    assert len(pages) >= 2, [page.n for page in pages]
    assert [page.n for page in pages] == list(range(2, 2 + len(pages)))
    moves = {move.code for page in pages for move in page.fit}
    assert moves == {"fit.contents_continued"}
    assert {move.params["pages"] for page in pages for move in page.fit} == {len(pages)}
    first = " ".join(line.text for p in pages[0].primitives for line in p.lines)
    assert "In this edition" in first and "continued" not in first
    for page in pages[1:]:
        text = " ".join(line.text for p in page.primitives for line in p.lines)
        assert "In this edition, continued" in text
    named = {
        part.item_id
        for page in pages
        for part in page.primitives
        if part.group_id == "contents:list" and part.item_id is not None
    }
    assert sorted(named) == sorted(feature.item_id for feature in plan.features)
    index = [p for page in pages for p in page.primitives if p.group_id == "contents:rundown"]
    assert index, "the index prints"
    last = {p.y_px for p in pages[-1].primitives if p.group_id == "contents:rundown"}
    assert last, "on the page that ends the list"
    box = print_box(load_style(), FRAME.model_copy(update={"height_px": 430}), "contents")
    for page in pages:
        deepest = max(part.y_px + part.h_px for part in page.primitives)
        assert deepest <= box.bottom_px, (page.n, deepest)


def test_no_contents_primitive_leaves_its_frame() -> None:
    """Every contents page stays inside the frame's content box, on every edition and frame.

    The rows are measured for the frame they print in: a one-column phone frame must not get
    the two-column a4 offsets (lane C's census: 169 findings, a title at x=68 with w=342 whose
    right edge is 410 against a content right of 366).
    """
    style = load_style()
    facts = load_facts()
    wrong: list[tuple[str, str, str, int, int]] = []
    for key in EDITIONS:
        plan = _plan(key)
        for frame in style.frames:
            pages = contents_pages(style, plan, facts, cuts_for(style), frame, refs={})
            left = frame.margin_left_px
            right = frame.width_px - frame.margin_right_px
            box = inset(style, frame, "contents")
            for page in pages:
                for primitive in page.primitives:
                    if primitive.role == "folio":
                        continue
                    if (
                        primitive.x_px < left
                        or primitive.x_px + primitive.w_px > right
                        or primitive.y_px + primitive.h_px > box.bottom_px
                    ):
                        wrong.append(
                            (key, frame.frame_id, primitive.role, primitive.x_px, primitive.w_px)
                        )
    assert not wrong, wrong[:6]


def test_a_contents_page_records_the_slack_it_leaves() -> None:
    """A page that does not fill its foot says so: `slack_px` is the room it left (page kit §5).

    The rows spread to the foot when they can; a continuation page with two rows cannot, and a
    record of 0 there is a lie the critic is right to refuse.
    """
    style = load_style()
    pages = _contents_pages("weekend", height_px=430)
    box = inset(style, style.frames[0].model_copy(update={"height_px": 430}), "contents")
    for page in pages:
        deepest = max(primitive.y_px + primitive.h_px for primitive in page.primitives)
        assert page.slack_px == max(box.bottom_px - deepest, 0), (page.n, page.slack_px, deepest)


def test_the_contents_fills_its_page() -> None:
    """The rows take the page's height but stop at its foot margin (§8, §14.7 DK0414)."""
    page = _contents()
    box = inset(STYLE, FRAME, "contents")
    deepest = max(primitive.y_px + primitive.h_px for primitive in page.primitives)
    assert deepest > box.bottom_px - FOOT_AIR_PX - 40, f"{deepest} of {box.bottom_px}"
    assert deepest <= box.bottom_px - FOOT_AIR_PX, "the last line stays out of the foot margin"
    pages = [p for p in page.primitives if p.type == "text" and p.x_px > FRAME.margin_left_px + 500]
    assert pages, "the page number sits at the right of its row"


def test_the_cover_date_and_the_folio_print_small_caps_with_their_tracking() -> None:
    """The style's `caps` and `tracking_px` reach the plan, set, and measured (DK0392).

    The reader draws the plan and measures nothing (§2.1), so a tracked small-caps label must
    arrive as capitals with its tracking stated: the style role says it, the composer sets it,
    and the measured line width includes the tracking it will be drawn with.
    """
    page = _cover()
    date = next(
        primitive
        for primitive in page.primitives
        if primitive.type == "text" and primitive.role == "label"
    )
    assert date.caps is True
    assert date.tracking_px == pytest.approx(1.0)
    assert all(line.text == line.text.upper() for line in date.lines), date.lines
    # The line is measured with its tracking: a tracked label is wider than the bare words.
    cut, size_px = date.cut, date.size_px
    assert cut is not None and size_px is not None, "a text part states its cut and its size"
    bare = width_px(" ".join(line.text for line in date.lines), CUTS[cut], size_px)
    assert date.lines[0].width_px >= bare

    folio = foot(STYLE, _plan(), FRAME, 7, cuts=CUTS)
    for primitive in folio:
        if primitive.type != "text":
            continue
        assert primitive.caps is True
        # Re-pinned by the token sheet (D10): the folio tracks at the sheet's .08em = 0.88 px
        # at 11 px, not the old 1 px.
        assert primitive.tracking_px == pytest.approx(0.88)
        assert all(line.text == line.text.upper() for line in primitive.lines)


# --- the cover's five slots: the words the blocks wait for ------------------------------
#
# DK0392's cover blocks state slots the flow must fill: the date as the paper writes it, the
# sitting, the lead's section and page, and the folio's shape. An unfilled slot prints
# nothing (and records a finding), so each one is proved here as a printed word.


def test_the_cover_s_date_line_reads_the_long_date() -> None:
    """`Friday 13 November 2026`, never ISO: the paper writes its own date."""
    plan = _plan("reading")
    words = edition_words(load_style(), plan)
    assert words["edition.date"] == "Friday 13 November 2026"
    assert plan.date.isoformat() not in words["edition.date"]


def test_the_cover_s_date_line_names_the_sitting_and_the_reader() -> None:
    """The right-hand label is the sitting, never the preset's name: `Sixty minutes for Dhruv`."""
    style = load_style()
    plan = _plan("reading")
    words = edition_words(style, plan)
    assert words["edition.sitting"] == "Sixty minutes for Dhruv"
    assert plan.label not in words["edition.sitting"]


def test_the_sitting_spells_the_short_band_in_the_paper_s_words() -> None:
    """A five-minute sitting prints `Five minutes for Dhruv`, not `5 min`."""
    plan = _plan("morning")
    assert edition_words(load_style(), plan)["edition.sitting"] == "Five minutes for Dhruv"


def test_the_lead_s_label_names_its_section_and_its_page() -> None:
    """`Lead   To read   page 3`: the label says where the lead's kind sits in the paper."""
    style = load_style()
    plan = _plan("reading")
    refs = {item_id: index + 3 for index, item_id in enumerate(plan.order)}
    page = cover_page(style, plan, load_facts(), cuts_for(style), FRAME, refs=refs)
    label = " ".join(
        line.text.lower()
        for primitive in page.primitives
        for line in primitive.lines
        if line.text.lower().startswith("to read") or " page " in line.text.lower()
    )
    assert "to read" in label, label
    assert f"page {refs[_lead(plan)]}" in label, label


def test_a_day_without_rundown_rows_prints_no_zero() -> None:
    """A zero cell is not printed: a paper with no rundown rows never says `0 items`."""
    style = load_style()
    plan = _plan("quiet").model_copy(update={"rundown": [], "counts": _counts(0)})
    words = edition_words(style, plan)
    # Truth2 keys the statement to its ledger numbers: compare the printed text, not the Keyed.
    assert "0 items" not in str(words["edition.statement"])
    assert "rundown" not in str(words["edition.statement"])


def _counts(rundown: int):
    """The plan's own counts, with one number changed."""
    from app.curated.contracts.editorial import Counts

    return Counts(features=2, rundown=rundown)


def test_the_folio_never_prints_an_internal_cover_shape() -> None:
    """Truth2 removed the internal shape slot: no folio takes or prints one (ADR §8)."""
    plan = _plan("reading")
    primitives = foot(load_style(), plan, FRAME, 1, cuts=CUTS)
    text = " ".join(line.text for primitive in primitives for line in primitive.lines).lower()
    assert "cover ·" not in text, text


def test_a_body_page_folio_prints_no_shape() -> None:
    """Only the cover has a shape to name, so a body page's foot says nothing about one."""
    primitives = foot(load_style(), _plan("reading"), FRAME, 7, cuts=CUTS)
    text = " ".join(line.text for primitive in primitives for line in primitive.lines).lower()
    assert "cover" not in text, text


def test_the_shape_words_are_the_six_approved_covers() -> None:
    """Six layouts, six folio names, each saying what the cover is."""
    from app.curated.flow.furniture.covers import LAYOUTS, shape_name

    names = {shape_name(layout) for layout in LAYOUTS.values()}
    assert names == {
        "Cover · quiet",
        "Cover · briefing",
        "Cover · sections",
        "Cover · video lead",
        "Cover · picture lead",
        "Cover · type only",
    }


def test_a_rundown_edition_s_folio_names_its_own_shape() -> None:
    """No feature leads, so the folio says `Cover · rundown`, never a layout it did not use."""
    from app.curated.flow.furniture.covers import cover_shape

    plan = next(one for one in load_editions() if one.edition_id == "days-quiet-rundown")
    assert plan.lead is None
    assert cover_shape(plan, load_facts()) == "Cover · rundown"


# --- which shape the day takes: each of the six on a day that should have it -----------


def _with_briefs(plan, count: int):
    """The plan, with `count` briefs in one rundown group and nothing else changed."""
    from app.curated.contracts.editorial import RundownGroup

    group = RundownGroup.model_construct(group_id="news", item_ids=[f"b{i}" for i in range(count)])
    return plan.model_copy(update={"rundown": [group]})


def _with_desks(plan, count: int = 3):
    """The plan, with `count` desks over its items."""
    from app.curated.contracts.editorial import DeskPlan

    desks = [
        DeskPlan.model_construct(
            desk_id=f"desk{i}",
            name=f"Desk {i}",
            format="feature",
            item_ids=[plan.lead] if plan.lead else [],
        )
        for i in range(count)
    ]
    return plan.model_copy(update={"desks": desks})


def test_a_thin_feature_list_with_a_heavy_rundown_is_a_briefing() -> None:
    """Two features and fifteen briefs is not a quiet day: the briefs are the day."""
    from app.curated.flow.furniture.covers import choose_cover

    plan = _with_briefs(_plan("morning"), 15)
    assert len(plan.features) <= 2
    assert choose_cover(plan, load_facts()).name == "briefing"


def test_a_paper_of_desks_leads_with_its_contents_even_with_many_briefs() -> None:
    """Five departments' briefs do not fit a cover: the cover says where everything is."""
    from app.curated.flow.furniture.covers import choose_cover

    plan = _with_desks(_with_briefs(_plan("heavy"), 12), 5)
    assert choose_cover(plan, load_facts()).name == "sections"


def test_a_watching_desk_paper_keeps_its_still() -> None:
    """The day's own shape (a video) beats the contents: a watching paper is a still."""
    from app.curated.flow.furniture.covers import choose_cover

    plan = _with_desks(_plan("watching"), 5)
    assert choose_cover(plan, load_facts()).name == "video-lead"


def test_the_quiet_rule_counts_the_whole_day() -> None:
    """A two-item day is quiet; the same day with a dozen briefs is not."""
    from app.curated.flow.furniture.covers import choose_cover

    facts = load_facts()
    assert choose_cover(_plan("quiet"), facts).name == "quiet"
    assert choose_cover(_with_briefs(_plan("quiet"), 12), facts).name == "briefing"


def test_a_sitting_past_ninety_nine_minutes_still_prints(monkeypatch) -> None:
    """A number past the words the paper spells prints as a number, never as a crash.

    DK0406 reached this when a desks tail returned no rows and a sitting's minutes ran to
    four figures: the date line is furniture, so a word it cannot spell must not stop a day.
    """
    from app.curated.flow.furniture import words as word_module

    plan = _plan("reading")
    monkeypatch.setitem(word_module.SITTING_MINUTES, "long", 1000)
    assert word_module.sitting_words(plan) == "1000 minutes for Dhruv"


def test_a_layout_block_prints_the_edition_s_own_words() -> None:
    """The briefing says `15 items` and its minutes; the contents says the statement.

    The layout blocks are the style's, and they name the edition's slots as well as the
    lead's: a body render that passed only the lead's words printed `items` alone.
    """
    style = load_style()
    plan = _plan("morning")
    facts = load_facts()
    page = cover_page(style, plan, facts, cuts_for(style), FRAME, refs={})
    text = " ".join(line.text for primitive in page.primitives for line in primitive.lines)
    count = str(len(pool(plan)))
    assert f"{count} items" in text, f"the briefing's count line is missing: {text}"
    # Truth2 keys the printed words: compare their text, not the Keyed wrapper.
    assert str(edition_words(style, plan)["edition.minutes"]).split()[0] in text


def test_the_cover_names_the_block_it_drew() -> None:
    """The drawn block is the cover's own name: `cover:briefing`, never one name for all."""
    style = load_style()
    plan = _plan("morning")
    page = cover_page(style, plan, load_facts(), cuts_for(style), FRAME, refs={})
    groups = {primitive.group_id for primitive in page.primitives if primitive.group_id}
    assert "cover:briefing" in groups, groups


def test_a_day_with_no_rundown_rows_promises_no_more_items() -> None:
    """`{rundown.more}` on a quiet cover: a zero cell is not printed, so it prints nothing."""
    plan = _plan("quiet")
    words = edition_words(load_style(), plan)
    # Truth2 keys the printed words: an empty Keyed is the new zero-cell form.
    assert not words["rundown.more"] and str(words["rundown.more"]) == "", words["rundown.more"]


def test_the_briefing_cover_prints_the_day_s_briefs_not_its_features() -> None:
    """`01  Title  ·  2 min`: the briefing cover is the briefs, which is what "briefing" means."""
    from app.curated.flow.furniture.covers import choose_cover
    from app.curated.flow.furniture.rows import layout_rows

    plan = _plan("morning")
    facts = load_facts()
    layout = choose_cover(plan, facts)
    assert layout.name == "briefing"
    rows = layout_rows(layout, plan, facts)
    briefs = [item_id for group in plan.rundown for item_id in group.item_ids]
    assert rows, "the briefing cover prints no row"
    assert rows[0].text.startswith("01  "), rows[0]
    assert facts[briefs[0]].title in rows[0].text, rows[0]
    assert all(facts[_lead(plan)].title != row.text[3:] for row in rows), "a feature is not a brief"


# --- the covers' own material: rows that fit, a contents cover that prints ---------------


def _forced(monkeypatch, shape: CoverName) -> None:
    """Draw the cover as `shape` on the day's own material.

    No fixture or corpus day takes every shape (DK0392's shoot forced them the same way), so
    a rule about one layout is proved on a day whose material the shape can print.
    """
    from app.curated.flow.furniture import cover as cover_module
    from app.curated.flow.furniture.covers import LAYOUTS

    monkeypatch.setattr(cover_module, "choose_cover", lambda *_, **__: LAYOUTS[shape])


def test_a_briefing_row_wider_than_the_measure_wraps_instead_of_clipping() -> None:
    """§15 rule 9: a headline is never cut.

    `morning`'s longest brief is 747 px set in a 646 px measure (`blocks._rows` states the
    drawn width), so the row prints as two lines and no line runs past the measure.
    """
    style = load_style()
    plan = _plan("morning")
    page = cover_page(style, plan, load_facts(), cuts_for(style), FRAME, refs={})
    rows = [one for one in page.primitives if one.type == "rows"]
    assert rows, "the briefing cover prints its rows"
    over = [line for one in rows for line in one.lines if line.width_px > FRAME.content_px]
    assert over == [], [line.text for line in over]
    assert len(rows[0].lines) > 6, "the two long rows take a second line each"


def test_a_row_that_cannot_wrap_in_two_lines_gives_way_and_says_so() -> None:
    """A title longer than two lines is not printed, and the page states `fit.cover_row`."""
    style = load_style()
    plan = _plan("morning")
    facts = dict(load_facts())
    first = next(item_id for group in plan.rundown for item_id in group.item_ids)
    long_title = "The " + "absurdly " * 40 + "long headline"
    facts[first] = facts[first].model_copy(update={"title": long_title})
    page = cover_page(style, plan, facts, cuts_for(style), FRAME, refs={})
    assert page.finding is not None, "the cover gives a row no two lines and says nothing"
    assert page.finding.code == "fit.cover_row", page.finding
    text = " ".join(line.text for primitive in page.primitives for line in primitive.lines)
    assert "absurdly" not in text, "a row that cannot print in two lines is not printed at all"


def test_a_sections_cover_leads_with_a_display_story(monkeypatch) -> None:
    """The sections cover's entry point is the lead story at display weight, not rows of desks."""
    _forced(monkeypatch, "sections")
    style = load_style()
    plan = _plan("weekend")
    facts = load_facts()
    page = cover_page(style, plan, facts, cuts_for(style), FRAME, refs={})
    lead = facts[_lead(plan)]
    # Cover3 (24 Nov): the section cover's lead group became `cover-sections-display`
    # when the cover gained its one-line reason, rank and list blocks. The story is
    # still at display weight; only the group key moved with that anatomy.
    # Re-pinned by the token sheet (D2, PENDING:craft2): the sections plate's lead is set in
    # the sheet's `feature-title` (30 px) today. The 44 px `cover-lead` role is CRAFT2's
    # wiring; when they set the lead in it this floor rises with the plate, and the test that
    # names `cover-lead` (test_curated_tokens) fails first if the role is wired without this.
    display = [
        one
        for one in page.primitives
        if one.type == "text"
        and one.group_id == "cover-sections-display"
        and (one.size_px or 0) >= 30
    ]
    assert display, "the sections cover prints no display-weight story"
    words = " ".join(line.text for line in display[0].lines)
    assert lead.title in words, words


def test_a_sections_cover_prints_each_pick_once(monkeypatch) -> None:
    """The ranked picks after the lead print once, at row weight, and name the day's stories."""
    _forced(monkeypatch, "sections")
    style = load_style()
    plan = _plan("weekend").model_copy(update={"rundown": []})
    facts = load_facts()
    page = cover_page(style, plan, facts, cuts_for(style), FRAME, refs={})
    text = [line.text for one in page.primitives for line in one.lines]
    picks = [
        one
        for one in page.primitives
        if one.type == "text" and one.group_id == "cover:list" and (one.size_px or 0) == 24
    ]
    assert picks, "the sections cover prints no ranked picks"
    other = next(feature.item_id for feature in plan.features if feature.item_id != plan.lead)
    assert sum(facts[other].title in line for line in text) == 1, "the pick prints once"


def test_a_sections_cover_says_its_statement_once(monkeypatch) -> None:
    """The layout block prints the edition's statement; the end line does not say it again."""
    _forced(monkeypatch, "sections")
    style = load_style()
    plan = _plan("weekend")
    page = cover_page(style, plan, load_facts(), cuts_for(style), FRAME, refs={})
    statement = edition_words(style, plan)["edition.statement"]
    text = " ".join(line.text for primitive in page.primitives for line in primitive.lines)
    assert statement, "the day states a statement"
    # Truth2 keys the statement; the page still prints the same words exactly once.
    assert text.count(str(statement)) == 1, text
