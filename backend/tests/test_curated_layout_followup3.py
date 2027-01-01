"""Witnesses for PR #461 followup-3: blind retest-3 and review blockers."""

from __future__ import annotations

import urllib.parse

from app.curated.flow.book import cuts_for
from app.curated.flow.desk_compositions import candidates
from app.curated.flow.feature_page import feature_page
from app.curated.flow.furniture.head import folio_band
from app.curated.flow.pages import page_end
from app.curated.flow.pages.page_end_hole import page_holes
from app.curated.styles import load_style
from tests.test_curated_colophon import _compose as _colophon_compose
from tests.test_curated_contents_desks import _pages as _contents_pages
from tests.test_curated_contents_desks import _plan as _contents_plan
from tests.test_page_end_hole import (
    CUTS,
    FRAME,
    _briefing_plan,
    _known,
    _line,
    _page,
    _paper,
)
from tests.test_picture_crop import picture
from tests.wall_fixtures import FORM_DESK, videos, walled_style


def _feature_style():
    style = walled_style(FORM_DESK)
    record = style.desk_row("clips")
    assert record is not None
    spec = next(c.spec() for c in candidates(record) if c.form == "feature")
    return style, spec, cuts_for(style)


def test_a_stored_mid_word_title_prints_complete_words() -> None:
    from app.curated.contracts.title_key import display_title

    title = (
        "Anduril\u2019s Palmer Luckey Says Preventing World War III Could Be Key to Elon "
        "Musk\u2019s Mars Ambitions: \u2018Buildi"
    )
    shown = display_title(title)
    assert "Buildi" not in shown
    assert shown.endswith("\u2026")
    assert "Anduril\u2019s Palmer Luckey Says Preventing World War III" in shown
    style, spec, cuts = _feature_style()
    frame = next(one for one in style.frames if one.frame_id == "phone")
    item = videos(1)[0].model_copy(update={"title": title})
    drawn = feature_page(
        style,
        {item.item_id: item},
        [item.item_id],
        frame=frame,
        spec=spec,
        cuts=cuts,
        tape=False,
    )
    title_part = next(one for one in drawn.primitives if one.role == "title")
    printed = " ".join(line.text for line in title_part.lines or ())
    assert "Buildi" not in printed
    assert "Mars Ambitions: \u2026" in printed


def test_a_wall_of_one_screen_prints_the_singular_head() -> None:
    from tests.test_curated_screen_print import _paper

    paper = _paper(videos(2), desks=(FORM_DESK,))
    words = [
        " ".join(line.text for line in one.lines)
        for page in paper.pages
        for one in page.primitives
        if one.lines
    ]
    assert any("1 screen" in one for one in words), words
    assert not any("1 screens" in one for one in words), words


def test_the_colophon_sheet_has_one_tile_for_every_page() -> None:
    plan = _colophon_compose("phone")
    colophon = [page for page in plan.pages if page.section == "colophon"]
    last = colophon[-1]
    svg = ""
    for one in last.primitives:
        if one.type == "picture" and str(one.src or "").startswith("data:image/svg+xml"):
            decoded = urllib.parse.unquote(str(one.src).split(",", 1)[1])
            if decoded.count("<rect") >= 3 * len(plan.pages):
                svg = decoded
    assert svg, "the last colophon page prints the press sheet"
    assert svg.count("<rect") // 3 == len(plan.pages)
    first = colophon[0]
    caption = next(
        one
        for one in first.primitives
        if any("pages in this frame" in line.text for line in one.lines or ())
    )
    numeric = [
        one
        for one in first.primitives
        if one is not caption
        and one.lines
        and one.lines[0].text.strip().isdigit()
        and abs(one.x_px - caption.x_px) <= 2
        and one.y_px < caption.y_px
    ]
    assert numeric and int(max(numeric, key=lambda one: one.y_px).lines[0].text) == len(plan.pages)


def _quarter_value(text: str) -> float:
    glyphs = {"\u00bc": 0.25, "\u00bd": 0.5, "\u00be": 0.75}
    body = text.replace(" min", "").strip()
    whole = 0
    for glyph, value in glyphs.items():
        if glyph in body:
            body = body.replace(glyph, "")
            whole += value
    return whole + (int(body) if body.strip().isdigit() else 0)


def test_contents_weights_sum_to_the_header_reading_time() -> None:
    plan = _contents_plan()
    numbers = {
        key: (
            value.model_copy(update={"value": 1.75})
            if key == "desk.news.read"
            else value.model_copy(update={"value": 0.75})
            if key == "desk.youtube.read"
            else value.model_copy(update={"value": 2.5})
            if key == "edition.read"
            else value
        )
        for key, value in plan.ledger.numbers.items()
    }
    plan = plan.model_copy(update={"ledger": plan.ledger.model_copy(update={"numbers": numbers})})
    pages = _contents_pages(plan)
    weights = [
        " ".join(line.text for line in one.lines)
        for one in pages[0].primitives
        if (one.group_id or "") == "contents:weight" and one.role == "label"
    ]
    assert weights
    total = sum(_quarter_value(one) for one in weights)
    header = plan.ledger.numbers["edition.read"].value
    assert total == header, (weights, header)


def test_a_column_band_is_one_candidate_and_stays_inside_its_column() -> None:
    margin = FRAME.margin_left_px
    col = FRAME.columns_px[0]
    right = margin + col + FRAME.gutter_px
    left_line = _line("onpage", 1000)
    right_line = _line("onpage", 500).model_copy(update={"x_px": right, "w_px": col})
    paper = _paper(_page(5, [left_line, right_line]))
    closed = page_end.fill_last_page(paper, _briefing_plan(), load_style(), _known(), CUTS)
    page = closed.pages[0]
    band = [
        one
        for one in page.primitives
        if "band" in str(one.group_id or "") and one.role not in ("body", "rule")
    ]
    assert band
    assert all(one.x_px >= right - 1 for one in band)
    assert all(one.x_px + one.w_px <= right + col + 1 for one in band)
    assert all(one.x_px + one.w_px <= FRAME.width_px for one in page.primitives)


def test_a_decorative_ground_word_does_not_hide_a_page_hole() -> None:
    ground = _line("ground", 1019).model_copy(
        update={
            "role": "label",
            "x_px": 74,
            "y_px": 960,
            "w_px": 646,
            "h_px": 59,
            "group_id": "room:ground",
            "item_id": None,
        }
    )
    paper = _paper(_page(5, [_line("brief", 500), ground]))
    assert page_holes(paper, FRAME, 0.18) == {5: 500}


def test_a_no_tape_feature_fits_its_long_title_and_deck_above_the_folio() -> None:
    style, spec, cuts = _feature_style()
    frame = next(one for one in style.frames if one.frame_id == "phone")
    folio_top = frame.height_px - folio_band(style, frame)
    item = videos(1)[0].model_copy(
        update={
            "title": (
                "Inside the Life of a Creative Who Downsized to a Compact Melbourne Apartment"
            ),
            "deck": (
                "After a lifetime of living in houses, Melbourne photographer, writer and "
                "creative Eryca Gr"
            ),
            "picture": picture(
                width=1280,
                height=720,
                subject=(0.1, 0.1, 0.9, 0.9),
                coverage=0.2,
            ),
        }
    )
    drawn = feature_page(
        style,
        {item.item_id: item},
        [item.item_id],
        frame=frame,
        spec=spec,
        cuts=cuts,
        tape=False,
    )
    rule = next(one for one in drawn.primitives if one.type == "rule" and one.h_px > 40)
    assert rule.y_px + rule.h_px <= folio_top
    assert all(
        one.y_px + one.h_px <= folio_top for one in drawn.primitives if one.y_px >= rule.y_px
    )
    assert all(one.x_px >= 0 and one.x_px + one.w_px <= frame.width_px for one in drawn.primitives)


def test_a_phone_display_headline_has_no_isolated_single_word_line() -> None:
    style, spec, cuts = _feature_style()
    frame = next(one for one in style.frames if one.frame_id == "phone")
    item = videos(1)[0].model_copy(
        update={"title": "We\u2019re Giving Away Five Vitra Uten.Silo RE II Organisers"}
    )
    drawn = feature_page(
        style,
        {item.item_id: item},
        [item.item_id],
        frame=frame,
        spec=spec,
        cuts=cuts,
        tape=True,
    )
    title = next(one for one in drawn.primitives if one.role == "title")
    lines = [line.text for line in title.lines or ()]
    assert " ".join(lines) == item.title
    assert all(len(line.split()) > 1 for line in lines), lines
