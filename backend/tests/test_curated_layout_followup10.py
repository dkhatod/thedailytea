"""Witnesses for PR #461 followup-10: blind 461-9 F-004..F-009.

- F-009: a cover-claimed still prints once; a demoted lead picture already on the cover prints
  no interior figure.
- F-004/F-005/F-008: a single-column story re-pours across its own pages at one measured depth,
  keeping every line, instead of leaving a large blank field above the folio.
- F-006/F-007: a foot-anchored band closes the visible gap above the folio, not the hole below
  where the band first sat.
"""

from __future__ import annotations

from dataclasses import replace
from typing import Any

from app.curated.contracts.page_plan import Page, PagePlan, Primitive, TextLine
from app.curated.flow.book import cuts_for
from app.curated.flow.column_items import src_key
from app.curated.flow.pages import page_end
from app.curated.flow.section_types import Built
from tests.curated_editor_fixtures import edit, edition, facts
from tests.test_page_end_hole import FOOT, STYLE, _briefing_paper, _briefing_plan, _known

CUTS = cuts_for(STYLE)
A4 = next(one for one in STYLE.frames if one.frame_id == "a4")
PHONE = next(one for one in STYLE.frames if one.frame_id == "phone")


def test_a_cover_claimed_picture_is_not_printed_again_by_a_demoted_lead() -> None:
    """F-009: the cover is page one; the body defers to the still it already claimed."""
    from app.curated.flow.feature_sections import _column_figure

    item = facts("pictured", minutes=6, words=900, picture=True)
    assert item.picture is not None
    cover = Built(
        style=STYLE,
        plan=edit(edition(item)),
        facts={item.item_id: item},
        cuts=CUTS,
        frame_width=A4.content_px,
        column_width=A4.columns_px[0],
        gutter_px=A4.gutter_px,
        scale=0.0,
        drawn={src_key(item.picture.url)},
    )
    assert _column_figure(cover, item) == [], "the cover's still printed twice inside"
    fresh = replace(cover, drawn=set())
    figure = _column_figure(fresh, item)
    assert any(part.type == "picture" for one in figure for part in one.parts)


def _line(text: str) -> TextLine:
    return TextLine(text=text, width_px=346)


def _body(lines: list[TextLine]) -> Primitive:
    return Primitive(
        type="text",
        role="body",
        x_px=22,
        y_px=60,
        w_px=346,
        h_px=27 * len(lines),
        cut=STYLE.fonts[STYLE.types["body"].cut].metrics_id,
        size_px=18.0,
        line_px=27.0,
        lines=lines,
        item_id="story",
        group_id="body:0",
    )


def _story_paper() -> PagePlan:
    first = Page(
        n=1,
        role="body",
        slack_px=0,
        primitives=[_body([_line(f"first {index}") for index in range(26)])],
    )
    second = Page(
        n=2,
        role="body",
        slack_px=0,
        primitives=[_body([_line(f"last {index}") for index in range(4)])],
    )
    return PagePlan.model_construct(
        edition_id="probe",
        frame_id="phone",
        pages=[first, second],
        printed_bodies={"story": object()},
        findings=[],
    )


def test_a_single_column_story_re_pours_evenly_across_its_pages() -> None:
    """F-004/F-005/F-008: both pages end at one depth and no line is lost or repeated."""
    from app.curated.flow.pages.page_balance import balance_story_pages

    paper, reasons = balance_story_pages(_story_paper(), PHONE, STYLE, set())
    assert [one.code for one in reasons] == ["layout.story_balanced"]
    bottoms = []
    lines = []
    for page in paper.pages:
        assert any(move.code == "fit.leave_slack_at_foot" for move in page.fit)
        deepest = max(one.y_px + one.h_px for one in page.primitives)
        bottoms.append(deepest)
        lines.extend(line.text for one in page.primitives for line in (one.lines or ()))
    assert len(set(bottoms)) == 1, f"pages end at different depths: {bottoms}"
    assert len(lines) == 30 and len(set(lines)) == 30, "a word line was lost or repeated"


def test_a_two_column_story_is_not_re_poured_by_the_single_column_balancer() -> None:
    """F-004/F-005 are single-column holes; a two-column page shares room by column."""
    from app.curated.flow.pages.page_balance import balance_story_pages

    paper = _story_paper()
    out, reasons = balance_story_pages(paper, A4, STYLE, set())
    assert reasons == []
    assert [page.primitives for page in out.pages] == [page.primitives for page in paper.pages]


def test_a_foot_anchored_band_closes_the_gap_above_the_folio() -> None:
    """F-006/F-007: the band sits in the visible gap, leaving under 15% blank at the foot."""
    closed = page_end.fill_last_page(_briefing_paper(), _briefing_plan(), STYLE, _known(), CUTS)
    page = closed.pages[0]
    deepest: Any = max(
        (one.y_px + one.h_px for one in page.primitives if one.role not in ("folio", "masthead")),
        default=0,
    )
    assert FOOT - deepest <= 0.15 * A4.height_px, (
        f"foot gap {FOOT - deepest}px exceeds 15% of {A4.height_px}px"
    )


def test_a_foot_anchored_band_is_refused_when_no_room_stands_above_the_foot() -> None:
    """A band is never slid past the content foot to satisfy the deepest-ink clamp."""
    from app.curated.flow.pages.page_end_foot import foot_anchored

    foot = A4.height_px - A4.margin_bottom_px
    cut = STYLE.fonts[STYLE.types["body"].cut].metrics_id
    lines = [_line("band")]
    band = [
        Primitive(
            type="text",
            role="label",
            x_px=74,
            y_px=0,
            w_px=306,
            h_px=180,
            cut=cut,
            size_px=18.0,
            line_px=27.0,
            lines=lines,
        )
    ]
    ink = [
        Primitive(
            type="text",
            role="body",
            x_px=74,
            y_px=foot - 54,
            w_px=306,
            h_px=54,
            cut=cut,
            size_px=18.0,
            line_px=27.0,
            lines=lines,
        )
    ]
    assert foot_anchored(band, ink, A4, STYLE, foot - 300, foot) == []
