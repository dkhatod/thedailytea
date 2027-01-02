"""A picture's stated size survives the conversion, so an icon is not a picture.

Live 2026-11-16 A4 printed 58 pages for one day, and eleven of them held one Hacker
News story: 58 pictures, 57 of them the page's own 16x16 favicons and 9x11 sort arrows.
The page states both sizes on the `<img>` tag, the converter threw them away, and every
icon became a block with no size — which the paper draws at a column's width.

The block set reserved `width`/`height` for a picture (`facts.body._picture` reads them);
nothing wrote them. These tests pin the writer.
"""

from __future__ import annotations

from app.curated.facts.body import cleaned
from thedailytea_sdk.blocks import html_to_blocks

ICON = (
    '<img width="16" height="16" src="https://www.google.com/s2/favicons?domain_url=http://a.cab">'
)
ARROW = '<img width="9" height="11" src="https://majestic.com/static/images/icons/arrow_up.png">'


def test_a_stated_pixel_size_survives_the_conversion() -> None:
    """The page states 16x16; the block states it too, as whole pixels."""
    images = [block for block in html_to_blocks(f"<p>Copy.</p>{ICON}") if block["kind"] == "image"]
    assert images == [
        {
            "kind": "image",
            "url": "https://www.google.com/s2/favicons?domain_url=http://a.cab",
            "width": 16,
            "height": 16,
        }
    ]


def test_an_unstated_size_is_not_invented() -> None:
    """A picture with no stated size keeps none: the builder never guesses a measurement."""
    images = [
        block
        for block in html_to_blocks('<img src="https://example.test/photo.jpg">')
        if block["kind"] == "image"
    ]
    assert images == [{"kind": "image", "url": "https://example.test/photo.jpg"}]


def test_a_width_that_is_not_pixels_is_not_a_size() -> None:
    """`width="100%"` is a layout instruction; it states no pixels."""
    images = [
        block
        for block in html_to_blocks('<img width="100%" height="auto" src="https://a.test/b.jpg">')
        if block["kind"] == "image"
    ]
    assert "width" not in images[0] and "height" not in images[0]


def test_a_live_favicon_never_reaches_the_body() -> None:
    """End to end: the stated 16 px makes the existing minimum drop it, as `beacon`."""
    body = cleaned(html_to_blocks(f"<p>The board met on Tuesday.</p>{ICON}{ARROW}"))
    assert [block.kind for block in body.blocks] == ["paragraph"]
    assert [edit[0] for edit in body.edits] == ["beacon", "beacon"]


def test_a_real_picture_keeps_its_stated_shape() -> None:
    """Negative control: a story photograph above the minimum stays, sized as the page shows it."""
    body = cleaned(
        html_to_blocks('<p>Copy.</p><img width="800" height="450" src="https://a.test/photo.jpg">')
    )
    picture = body.blocks[1].picture
    assert picture is not None
    assert (picture.px_w, picture.px_h, picture.aspect) == (800, 450, "16:9")
