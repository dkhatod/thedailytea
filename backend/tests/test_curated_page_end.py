"""The page end's furniture and the drop cap that opens a read (NR1f/NR1g, owner D170/D185).

The drop cap is a typographer's measure: its ink spans `initial_lines` body lines, by the face's
own cap-height metric (`flow.blocks._initial_font_px`), and a paragraph that opens on a quotation
mark takes none (`flow.pieces`' `cap_index`). These are the fixture that proves the 'L' the
handoff asked for; the real page's L is on 1 Dec A4 p12 and 30 Nov A4 p11.
"""

from __future__ import annotations

from app.curated.contracts.blocks import BodyBlock, Picture
from app.curated.contracts.page_plan import Primitive
from app.curated.flow.book import cuts_for
from app.curated.flow.page_offers import own_picture
from app.curated.flow.pieces import body_items
from app.curated.flow.write import column_primitives
from app.curated.styles import load_style
from tests.curated_editor_fixtures import facts

STYLE = load_style()
CUTS = cuts_for(STYLE)


def _opening(text: str) -> Primitive:
    """The printed first line of a body that opens with `text`, capped as the opener is."""
    block = BodyBlock(kind="paragraph", text=text, words=len(text.split()))
    item = facts("ell", minutes=6, words=600, ways=1).model_copy(update={"body": (block,)})
    items = body_items(STYLE, item, CUTS, 306, drop_cap=True)
    first = next(one for one in items if one.kind == "line")
    primitives, _ = column_primitives([first], 74, 107, 306)
    return primitives[0]


def test_drop_cap_L_is_drawn_at_the_style_s_own_measure() -> None:
    """A body that opens on 'L' draws the cap L, carved out of the line, at the row's size."""
    cap = _opening(
        "Long before the pier was rebuilt, the harbour's crews rowed out at dawn and "
        "counted the boats that had come home."
    )
    row = STYLE.types["body-dropcap"]
    assert cap.initial_text == "L"
    assert cap.initial_lines == row.initial_lines
    assert cap.initial_w_px is not None and cap.initial_w_px > 0
    assert cap.initial_font_px is not None and cap.initial_font_px > cap.size_px * 2
    assert not cap.lines[0].text.startswith("L"), "the cap is carved out, never drawn inside"


def test_a_quoted_opening_takes_no_cap() -> None:
    """A paragraph that opens on a quotation mark takes none: the letter belongs to the quote."""
    cap = _opening(
        "“Long before the pier was rebuilt,” the keeper said, “the crews rowed out at dawn "
        "and counted the boats that had come home.”"
    )
    assert cap.initial_text is None


def _with_image(kind: str, url: str):
    """One item whose body is a single image block of the stated kind."""
    picture = Picture.model_validate(
        {"kind": kind, "url": url, "px_w": 1200, "px_h": 800, "aspect": "3:2"}
    )
    block = BodyBlock(kind="image", picture=picture, caption="A chart", words=0)
    return facts("shot", minutes=6, words=600).model_copy(update={"body": (block,)})


def _offer(item):
    return own_picture(
        STYLE,
        CUTS,
        {item.item_id: item},
        item.item_id,
        printed_end=-1,
        top=100,
        width=306,
        used=set(),
        type_scale=None,
        min_px=80,
        max_px=600,
    )


def test_own_picture_refuses_a_screenshot_or_a_lettered_frame() -> None:
    """D211/G36: the page-end offer is the article's own photograph, never its words
    or a screenshot."""
    assert _offer(_with_image("screenshot", "https://example.test/chart.png")) is None
    photo = _offer(_with_image("photograph", "https://example.test/desk.jpg"))
    assert photo is not None, "a photograph is the article's own material"
    assert photo[1] >= 80
