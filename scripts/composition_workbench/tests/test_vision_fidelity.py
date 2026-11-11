"""Fidelity regressions for the studio pages.

Every test here is a case the owner found by reading the prototype, and each one would
have shipped a page that said something untrue about its material.
"""

from __future__ import annotations

import pytest
from composition_workbench import visions
from composition_workbench.model import Item
from composition_workbench.visions import (
    ASPECTS,
    image_key,
    mark_facts,
    pic,
    plate_row,
    spans_note,
)

S3 = "https://substack-post-media.s3.amazonaws.com/public/images/"


def item(*blocks: dict, title: str = "A story", deck: str | None = None) -> Item:
    return Item(
        id="x",
        title=title,
        source="test",
        body=tuple(blocks),
        deck=deck,
    )


def image(name: str, *, caption: str = "", alt: str = "") -> dict:
    return {"kind": "image", "url": f"{S3}{name}.jpg", "caption": caption, "alt": alt}


def paragraph(text: str) -> dict:
    return {"kind": "paragraph", "text": text}


@pytest.fixture(autouse=True)
def aspects(monkeypatch: pytest.MonkeyPatch) -> None:
    ASPECTS.clear()
    monkeypatch.setattr(visions, "ASPECTS", ASPECTS)


def set_aspect(url: str, aspect: float) -> None:
    ASPECTS[url] = aspect


def urls(html: str) -> list[str]:
    import re

    return re.findall(r'src="([^"]+)"', html)


def test_a_row_with_one_picture_left_does_not_repeat_the_used_one() -> None:
    """Two rows sharing a used set, with only one eligible picture remaining."""
    subject = item(image("a"), image("b"), paragraph("text"))
    first, second = f"{S3}a.jpg", f"{S3}b.jpg"
    set_aspect(first, 1.5)
    set_aspect(second, 1.5)
    used = {image_key(first)}

    html = plate_row(subject, [0, 1], used=used)

    assert urls(html) == [second]
    assert len(urls(html)) == 1


def test_no_eligible_picture_prints_nothing() -> None:
    """A page must not fall back to the last picture when none is a picture."""
    subject = item(image("banner"), paragraph("text"))
    set_aspect(f"{S3}banner.jpg", 9.0)

    assert pic(subject, 0) == ""
    assert plate_row(subject, [0, 1]) == ""
    assert pic(subject, 3) == ""


def test_proxy_variants_are_one_picture() -> None:
    """Different transform parameters are not different pictures."""
    wide = (
        "https://substackcdn.com/image/fetch/$s_!abc!,w_1456,c_limit/https%3A%2F%2F"
        "substack-post-media.s3.amazonaws.com%2Fpublic%2Fimages%2Fphoto.jpg"
    )
    narrow = (
        "https://substackcdn.com/image/fetch/$s_!abc!,w_800,c_limit/https%3A%2F%2F"
        "substack-post-media.s3.amazonaws.com%2Fpublic%2Fimages%2Fphoto.jpg"
    )
    assert image_key(wide) == image_key(narrow)

    subject = item(image("photo"), image("photo"), paragraph("text"))
    set_aspect(f"{S3}photo.jpg", 1.5)
    html = plate_row(subject, [0, 1])
    assert len(urls(html)) == 1


def test_a_picture_keeps_its_own_caption_and_alt() -> None:
    subject = item(
        image("a", caption="The room before the vote", alt="Delegates seated in a hall"),
        paragraph("text"),
    )
    set_aspect(f"{S3}a.jpg", 1.5)

    html = pic(subject, 0)

    assert "The room before the vote" in html
    assert 'alt="Delegates seated in a hall"' in html


def test_a_story_title_is_not_a_caption() -> None:
    subject = item(image("a", caption="A story", alt="A story"), paragraph("text"))
    set_aspect(f"{S3}a.jpg", 1.5)

    html = pic(subject, 0)

    assert "A story" not in html
    assert "Plate 1" in html


def test_note_reports_the_range_actually_printed() -> None:
    subject = item(*(paragraph(f"p{n}") for n in range(10)))

    assert spans_note(subject, [(2, 5)]) == "Excerpt · blocks 3 to 5 of 10"
    assert spans_note(subject, [(0, 10)]) == "End · complete story · 10 blocks"
    assert spans_note(subject, []) == "no text printed on this page"


def test_overlapping_ranges_are_refused() -> None:
    subject = item(*(paragraph(f"p{n}") for n in range(10)))
    with pytest.raises(ValueError):
        spans_note(subject, [(2, 6), (5, 9)])


def test_mark_draws_one_ring_per_story_and_fills_by_picture() -> None:
    with_picture = item(image("a"), paragraph("text"))
    without = item(paragraph("text"))
    set_aspect(f"{S3}a.jpg", 1.5)

    facts = mark_facts([with_picture, without, with_picture])

    assert facts["stories"] == 3
    assert facts["rings"] == 3
    assert [filled for _, filled in facts["rows"]] == [True, False, True]
    assert facts["filled"] == 2
    assert facts["truncated"] is False


def test_mark_says_when_it_cannot_draw_every_story() -> None:
    stories = [item(paragraph("text")) for _ in range(14)]
    facts = mark_facts(stories)
    assert facts["rings"] == 10
    assert facts["stories"] == 14
    assert facts["truncated"] is True
