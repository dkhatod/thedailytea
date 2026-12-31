"""Synthetic witnesses for summary duplication and one-picture identity across host forms."""

from __future__ import annotations

from app.curated.contracts.facts import BodyBlock
from app.curated.contracts.picture_address import src_key
from app.curated.contracts.plates import printed_picture
from app.curated.facts.body import cleaned
from app.curated.facts.body_summary import deck_with_edits, dedeck_with_edits
from app.curated.facts.pictures import same_photograph, sized

PARAGRAPH = (
    "2026 is coming to a close, and it was a pretty big year for us at the show. "
    "For the last twelve months we explored viral hits and trends across the country."
)


def _picture(url: str, width: int, height: int):
    picture = sized(url=url, width=width, height=height)
    assert picture is not None
    return picture


def test_summary_after_a_leading_image_prints_once_beside_the_picture() -> None:
    image = BodyBlock(kind="image", picture=_picture("https://example.test/other.jpg", 800, 500))
    paragraph = BodyBlock(kind="paragraph", text=PARAGRAPH, words=len(PARAGRAPH.split()))
    deck, _ = deck_with_edits(PARAGRAPH, [image, paragraph])
    assert deck == PARAGRAPH
    kept, _ = dedeck_with_edits([image, paragraph], deck)
    assert [block.kind for block in kept] == ["image"]


def test_a_summary_cut_mid_word_after_an_image_is_never_repeated() -> None:
    image = BodyBlock(kind="image", picture=_picture("https://example.test/other.jpg", 800, 500))
    paragraph = BodyBlock(kind="paragraph", text=PARAGRAPH, words=len(PARAGRAPH.split()))
    clipped = PARAGRAPH[:45]
    deck, _ = deck_with_edits(clipped, [image, paragraph])
    assert deck == clipped
    kept, _ = dedeck_with_edits([image, paragraph], deck)
    assert [block.kind for block in kept] == ["image", "paragraph"]
    assert not kept[1].text.startswith(clipped[:30])


def test_published_form_ladder_addresses_are_one_picture_identity() -> None:
    hq = "https://i.ytimg.com/vi/abc123/hqdefault.jpg"
    mq = "https://i.ytimg.com/vi/abc123/mqdefault.jpg"
    assert src_key(hq) == src_key(mq)
    assert same_photograph(hq, mq) is True
    assert src_key(hq) != src_key("https://i.ytimg.com/vi/other/hqdefault.jpg")
    large = "https://assets.anilist.co/cover/large/bx1.png"
    medium = "https://assets.anilist.co/cover/medium/bx1.png"
    assert src_key(large) == src_key(medium)


def test_cleaned_drops_a_lead_copy_at_another_published_form() -> None:
    hq = "https://i.ytimg.com/vi/abc123/hqdefault.jpg"
    mq = "https://i.ytimg.com/vi/abc123/mqdefault.jpg"
    body = cleaned(
        [
            {"kind": "image", "url": mq},
            {"kind": "paragraph", "text": "The article keeps its own words here."},
        ],
        lead=hq,
    )
    assert [block.kind for block in body.blocks] == ["paragraph"]
    assert [(kind, text) for kind, text in body.edits] == [("duplicate_picture", mq)]


def test_printed_picture_resolves_a_published_form_to_its_record() -> None:
    lead = _picture("https://i.ytimg.com/vi/abc123/hqdefault.jpg", 480, 360)
    assert printed_picture("https://i.ytimg.com/vi/abc123/sddefault.jpg", lead, ()) is lead
