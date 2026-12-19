"""A promotional mark is not a picture, and it is never a beacon.

The owner's ruling (decisions row 28, 15 December 2026): an institution or brand mark printed
as a story's picture reads like an ad and breaks the immersion. So the paper drops it — and the
reason it records is `promotional_mark`, because a beam count nobody was meant to see and a mark
the source printed on purpose are different classes, and a colophon that says `beacon` lies
about why the page is text-led.

Two proofs per case: the class that refused it, and the neighbour that did not move.
"""

from __future__ import annotations

from datetime import UTC, datetime

from app.curated.contracts.facts import recorded_refusal
from app.curated.contracts.picture_facts import (
    PictureCapacity,
    is_beacon,
    measured_refusal,
)
from app.curated.contracts.picture_marks import is_promotional_mark
from app.curated.facts import StoredVersion, build_facts

AT = datetime(2026, 11, 13, 7, 0, tzinfo=UTC)
STORY = "The council approved the budget on Tuesday after a long debate."
MARK = "https://idw-online.de/en/institutionlogo40910"
PHOTO = "https://idw-online.de/de/newsimage430455?&size=screen"


def _version(**overrides: object) -> StoredVersion:
    payload: dict[str, object] = {
        "title": "Microplastics in household dust",
        "url": "https://example.test/story",
        "summary": "The council approved the budget on Tuesday.",
        "published_at": "2026-11-13T07:00:00+00:00",
        "body": [{"kind": "paragraph", "text": STORY}],
    }
    payload.update(overrides)
    return StoredVersion(
        item_id="i1",
        version_id="v1",
        source_id="src1",
        plugin_id="rss",
        type="article",
        payload=payload,
        published_at=AT,
        outlet="Test outlet",
    )


def _image(url: str, w: int | None = None, h: int | None = None) -> dict[str, object]:
    image: dict[str, object] = {"kind": "image", "url": url}
    if w and h:
        image["width"], image["height"] = w, h
    return image


def test_a_mark_is_named_a_promotional_mark_and_not_a_beacon() -> None:
    """The wire's own release picture: the address says what it is, the size says nothing."""
    capacity = PictureCapacity(px_w=1666, px_h=268)
    assert is_promotional_mark(MARK) is True
    assert is_beacon(MARK, width=1666, height=268) is False
    assert measured_refusal(url=MARK, capacity=capacity) == "promotional_mark"


def test_an_unmeasured_mark_still_reports_the_reason_it_was_refused() -> None:
    """`missing_file` is a fetch that failed; this picture was refused for what it is."""
    assert measured_refusal(url=MARK, capacity=PictureCapacity()) == "promotional_mark"


def test_a_story_whose_only_picture_is_a_mark_goes_text_led() -> None:
    facts = build_facts(_version(image={"url": MARK}))
    assert facts.picture is None
    assert [block.kind for block in facts.body] == ["paragraph"]
    assert recorded_refusal(facts) in ("no_picture", "promotional_mark")


def test_a_mark_in_a_body_is_recorded_as_a_promotional_mark() -> None:
    facts = build_facts(_version(body=[{"kind": "paragraph", "text": STORY}, _image(MARK)]))
    assert [block.kind for block in facts.body] == ["paragraph"]
    kinds = [edit.kind for edit in facts.body_edits]
    assert kinds == ["promotional_mark"], kinds


def test_a_photograph_is_unchanged() -> None:
    facts = build_facts(_version(image={"url": PHOTO, "width": 1480, "height": 400}))
    assert facts.picture is not None
    assert facts.picture.url == PHOTO
    assert facts.body_edits == []
    assert measured_refusal(url=PHOTO, capacity=PictureCapacity(px_w=1480, px_h=400)) is None


def test_a_counter_is_still_a_beacon() -> None:
    """The other class keeps its own rule: a mark's removal must not widen a beacon."""
    ledger = "https://example.test/wp-content/uploads/2024/06/pixel.gif"
    assert is_beacon(ledger, width=1, height=1) is True
    assert measured_refusal(url=ledger, capacity=PictureCapacity(px_w=1, px_h=1)) == "beacon"
