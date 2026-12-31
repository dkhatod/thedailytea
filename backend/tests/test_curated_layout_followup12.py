"""Witnesses for PR #461 followup-12: blind 461-11 F-001..F-003.

- F-001: a rubric heading keeps the two body lines after it through both the column fill
  chain and the single-column story balancer, and consecutive headings keep their spacing.
- F-002: the colophon desk headline uses a plural verb when the fallback pages bar wins.
- F-003: a body subhead balances its lines instead of leaving one word on the last line.
"""

from __future__ import annotations

from itertools import pairwise

from app.curated.contracts.facts import BodyBlock
from app.curated.contracts.page_plan import Page, PagePlan, Primitive, PrimitiveRole, TextLine
from app.curated.flow.book import cuts_for
from app.curated.flow.colophon_facts import ColophonBar, _desks_headline
from app.curated.flow.column_items import body_items, gap
from app.curated.flow.columns import Item, need
from app.curated.flow.pages.page_balance import balance_story_pages
from app.curated.styles import load_style
from tests.curated_editor_fixtures import facts

STYLE = load_style()
PHONE = next(one for one in STYLE.frames if one.frame_id == "phone")
A4 = next(one for one in STYLE.frames if one.frame_id == "a4")
CUTS = cuts_for(STYLE)
CUT = STYLE.fonts[STYLE.types["body"].cut].metrics_id


def _line(text: str) -> TextLine:
    return TextLine(text=text, width_px=340)


def _text(
    lines: list[TextLine],
    y: int,
    block_index: int,
    *,
    role: PrimitiveRole = "body",
    size_px: float = 18.0,
    line_px: float = 27.0,
    height: int | None = None,
) -> Primitive:
    return Primitive(
        type="text",
        role=role,
        x_px=22,
        y_px=y,
        w_px=346,
        h_px=height if height is not None else int(line_px * len(lines)),
        cut=CUT,
        size_px=size_px,
        line_px=line_px,
        lines=lines,
        item_id="story",
        block_index=block_index,
        line_index=0,
        group_id=f"body:{block_index}",
    )


def _heading(text: str, y: int, block_index: int) -> Primitive:
    return _text(
        [_line(text)], y, block_index, role="heading", size_px=17.5, line_px=21.0, height=21
    )


def _page(n: int, primitives: list[Primitive]) -> Page:
    return Page(n=n, role="body", slack_px=0, primitives=primitives)


def _story_pages() -> list[Page]:
    first = [
        _text([_line(f"before {index}") for index in range(10)], 60, 1),
        _heading("SteelSeries Aeon Pro", 354, 2),
        _heading("The Good", 399, 3),
        _text([_line("Excellent button")], 444, 4),
        _text([_line("Swappable battery")], 477, 5),
        _heading("The Bad", 528, 6),
        _text([_line("Rear buttons")], 573, 7),
        _text([_line("Alternative layout")], 606, 8),
        _text([_line(f"after {index}") for index in range(5)], 645, 9),
    ]
    second = [_text([_line(f"close {index}") for index in range(5)], 60, 10)]
    return [_page(1, first), _page(2, second)]


def _body_lines_after(page: Page, heading: Primitive) -> int:
    return sum(
        len(one.lines or ())
        for one in page.primitives
        if one.role == "body"
        and one.type == "text"
        and one.y_px > heading.y_px
        and one.item_id == heading.item_id
    )


def test_a_heading_keeps_the_chain_through_the_next_heading_and_two_lines() -> None:
    heading = Item(kind="heading", height_px=21, keep_with=2)
    second = Item(kind="heading", height_px=21, keep_with=2)
    one_line = Item(kind="line", height_px=27, first_line=0, whole_block_lines=1)
    two_lines = Item(kind="line", height_px=27, first_line=0, whole_block_lines=2)
    rest = Item(kind="line", height_px=27, first_line=1, whole_block_lines=2)
    chain = [
        heading,
        gap(12),
        gap(24),
        second,
        gap(12),
        gap(12),
        one_line,
        gap(6),
        two_lines,
        rest,
    ]
    expected = heading.height_px + 12 + 24 + need(chain, 3)
    assert need(chain, 0) == expected
    assert need(chain, 0) > (
        heading.height_px + 12 + 24 + second.height_px + 12 + 12 + one_line.height_px
    )


def test_story_balance_keeps_every_rubric_heading_with_two_body_lines() -> None:
    paper = PagePlan.model_construct(
        edition_id="probe",
        frame_id="phone",
        pages=_story_pages(),
        printed_bodies={"story": object()},
        findings=[],
    )
    out, reasons = balance_story_pages(paper, PHONE, STYLE, set())
    assert [one.code for one in reasons] == ["layout.story_balanced"]
    for page in out.pages:
        headings = sorted(
            (one for one in page.primitives if one.role == "heading"),
            key=lambda one: one.y_px,
        )
        for heading in headings:
            assert _body_lines_after(page, heading) >= 2, (
                f"heading {heading.lines[0].text!r} on page {page.n} keeps fewer than two lines"
            )
        for first, second in pairwise(headings):
            assert second.y_px - (first.y_px + first.h_px) >= int(STYLE.tokens.spacing_px[1]), (
                "consecutive headings lost the gap between them"
            )


def test_colophon_desk_headline_uses_a_plural_other_pages_subject() -> None:
    other = ColophonBar(STYLE.labels["colophon.desks.other"], 4, 0)
    news = ColophonBar("News", 3, 10)
    headline = _desks_headline(STYLE, [news, other])
    assert headline.startswith("Other pages take the most pages")
    assert "takes" not in headline
    assert _desks_headline(STYLE, [ColophonBar("News", 5, 12), other]).startswith(
        "News takes the most pages"
    )


def test_body_subhead_balances_away_from_a_single_word_last_line() -> None:
    item = facts("i1").model_copy(
        update={
            "body": [
                BodyBlock(
                    kind="heading",
                    text="Investigations and oversight",
                    level=3,
                    words=3,
                )
            ]
        }
    )
    items = body_items(STYLE, item, CUTS, A4.columns_px[0], A4.type_scale)
    heading = next(one for one in items if one.kind == "box")
    lines = [line.text for part in heading.parts for line in part.lines]
    assert len(lines) == 2, lines
    assert len(lines[-1].split()) > 1, f"single-word last line: {lines}"
