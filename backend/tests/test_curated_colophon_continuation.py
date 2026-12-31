"""The colophon's closing plate keeps its unit on the continuation page that has the room.

The beat row states the minimum share of the content height the last page keeps **free**
(`closing_plate_min_share`); the plate's caption and foot air are inside that room, not a
second gate. A continuation page that keeps the share prints the tile sheet and its caption
exactly once and leaves no blank hole; one below the share keeps neither (style row off).
"""

from __future__ import annotations

from types import SimpleNamespace
from urllib.parse import unquote

import pytest

from app.curated.contracts.page_plan import Page, Primitive
from app.curated.flow.book import cuts_for
from app.curated.flow.colophon_facts import ColophonInk
from app.curated.flow.furniture import colophon as furniture
from app.curated.styles import load_style

STYLE = load_style()
CUTS = cuts_for(STYLE)
FRAMES = {frame.frame_id: frame for frame in STYLE.frames}
#: The blind 461-8 pages: the recomposed phone continuation (53 inks) and A4 (28 inks).
COUNTS = {"phone": 53, "a4": 28}


def _band_page(frame, slack: int) -> Page:
    """A continuation page whose last text line sits slack px above the flow's foot."""
    bottom = frame.height_px - frame.margin_bottom_px
    deepest = bottom - slack
    return Page(
        n=2,
        role="colophon",
        section="colophon",
        slack_px=slack,
        primitives=[
            Primitive(
                type="rule",
                x_px=frame.margin_left_px,
                y_px=deepest - 2,
                w_px=frame.content_px,
                h_px=2,
                role="rule",
            )
        ],
    )


def _inks(count: int) -> tuple[ColophonInk, ...]:
    return tuple(ColophonInk(page_n=n, ink="#8a6420") for n in range(1, count + 1))


def _sheet(page: Page) -> list[Primitive]:
    return [
        one
        for one in page.primitives
        if one.type == "picture" and "tile" in (one.alt or "")
    ]


def _caption(page: Page) -> list[str]:
    return [
        line.text
        for one in page.primitives
        for line in (one.lines or ())
        if "whole paper on one sheet" in line.text
    ]


def _deepest(page: Page, frame) -> int:
    return max(
        one.y_px + one.h_px
        for one in page.primitives
        if one.role not in ("folio", "masthead")
    )


@pytest.mark.parametrize("frame_id", ["phone", "a4"])
def test_a_continuation_page_keeping_the_beat_free_share_prints_map_and_caption_once(
    frame_id: str,
) -> None:
    """The documented gate measures the page's free share, not the post-caption room.

    slack = min_share * content_h + 27: the page keeps the share the beat row states, but
    room after the caption and foot air is below the share. Before the fix the plate dropped
    whole, leaving the 239 px / 28.3 % blank hole blind-461-8 F-001 measured on phone p53.
    """
    frame = FRAMES[frame_id]
    content_h = frame.height_px - frame.margin_top_px - frame.margin_bottom_px
    beat = STYLE.beat
    min_free = int(content_h * beat.closing_plate_min_share)
    slack = min_free + 27
    page = furniture._closed(
        STYLE,
        frame,
        SimpleNamespace(inks=_inks(COUNTS[frame_id])),
        CUTS,
        _band_page(frame, slack),
    )
    sheets = _sheet(page)
    assert len(sheets) == 1, "the closing page prints exactly one tile map"
    assert unquote(sheets[0].src).count("<rect") == COUNTS[frame_id] * 3
    assert len(_caption(page)) == 1, "the caption prints exactly once with the map"
    assert any(one.code == "fit.colophon_sheet" for one in page.fit)
    bottom = frame.height_px - frame.margin_bottom_px
    assert bottom - _deepest(page, frame) <= 0.15 * frame.height_px, "no blank hole remains"


@pytest.mark.parametrize("frame_id", ["phone", "a4"])
def test_a_continuation_page_below_the_beat_free_share_prints_no_plate(frame_id: str) -> None:
    """A page that does not keep the beat's share still prints no plate (the style row wins)."""
    frame = FRAMES[frame_id]
    content_h = frame.height_px - frame.margin_top_px - frame.margin_bottom_px
    min_free = int(content_h * STYLE.beat.closing_plate_min_share)
    page = furniture._closed(
        STYLE,
        frame,
        SimpleNamespace(inks=_inks(COUNTS[frame_id])),
        CUTS,
        _band_page(frame, min_free - 20),
    )
    assert not _sheet(page)
    assert not _caption(page)

