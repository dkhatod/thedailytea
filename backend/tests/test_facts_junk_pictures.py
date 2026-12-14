"""A stored body prints photographs, not the page's avatars, logos and widget frames.

DK0402 measured these on `harness-local/corpus/real/`: a comment form's 40x40
"firework-loading" frame with red dots printed as a picture on a live section page, gravatar
and GitHub avatars, app-store badges, a site's `.svg` logotype, and one photograph twice under
two crop queries. Every address below is copied from a private day.

The rules are `facts.pictures.is_beacon` (a stated size at or under 64 px in a body, and one
closed list of furniture addresses) and `facts.body.cleaned` (the same picture met before).
"""

from __future__ import annotations

import pytest

from app.curated.contracts.picture_facts import PictureCapacity, measured_refusal
from app.curated.facts.body import cleaned
from app.curated.facts.pictures import is_beacon

AVATARS = [
    "https://secure.gravatar.com/avatar/?s=32&d=mm&r=g",
    "https://2.gravatar.com/avatar/e7ccfd42722fdb89c0fdea2f473152c14ab978bc1974acc4d6?s=40&d=identicon",
    "https://avatars.githubusercontent.com/u/95752873?s=60&v=4",
]
LOGOS = [
    "https://www.wired.com/verso/static/wired-us/assets/logo-reverse.svg",
    "https://s2.dev/s2-logotype.svg?dpl=dpl_5psJNq3YzTCo9RfBNnqod4EKsNu2",
    "http://groundworkcollaborative.org/wp-content/themes/groundwork/assets/img/logo-04.svg",
]
BADGES = [
    "https://github.com/OpenTodoApp/OpenTodo/actions/workflows/ci.yml/badge.svg",
    "https://github.com/OpenTodoApp/OpenTodo/raw/main/docs/images/badges/app-store.svg",
]
PLACEHOLDERS = [
    # The comment form's frame, 40x40, that printed on the live section page.
    "https://cdn.arstechnica.net/wp-content/themes/ars-v9/public/images/firework-loading.gif",
    "https://example.test/wp-content/uploads/comment-placeholder.png",
]
PHOTOGRAPH = (
    "https://cdn.arstechnica.net/wp-content/uploads/2024/06/huang_computex_2024-1152x648.jpg"
)


def body_of(*urls: str) -> list[dict[str, object]]:
    """A stored body: a paragraph of copy, then the pictures."""
    return [{"kind": "paragraph", "text": "The board met on Tuesday and said nothing."}] + [
        {"kind": "image", "url": url} for url in urls
    ]


@pytest.mark.parametrize("url", AVATARS + BADGES + PLACEHOLDERS)
def test_furniture_is_not_a_picture(url: str) -> None:
    assert is_beacon(url) is True


@pytest.mark.parametrize("url", LOGOS)
def test_a_logotype_is_a_promotional_mark_and_not_a_beacon(url: str) -> None:
    """The owner's ruling (decisions row 28): a mark reads like an ad, and it is not a counter.

    Both classes drop the picture and neither may borrow the other's name: `is_beacon` says
    ``False`` here, and the refusal the colophon prints is `promotional_mark`.
    """
    assert is_beacon(url) is False
    capacity = PictureCapacity(px_w=800, px_h=300)
    assert measured_refusal(url=url, capacity=capacity) == "promotional_mark"


def test_a_stated_forty_pixel_frame_is_not_a_picture() -> None:
    """The live comment frame states 40x40 and printed on a section page."""
    frame = "https://cdn.arstechnica.net/wp-content/themes/ars-v9/public/images/firework-loader.gif"
    body = cleaned(body_of(frame))
    assert [block.kind for block in body.blocks] == ["paragraph"]
    assert [kind for kind, _ in body.edits] == ["beacon"]


def test_a_divider_banner_is_not_a_picture() -> None:
    """A 1503x65 divider states 1456x63 on the page: 63 px tall is a rule, not a photograph."""
    divider = body_of("https://example.test/substackcdn/1d4aad9d_1503x65.png")
    divider[1]["width"], divider[1]["height"] = 1456, 63
    assert [block.kind for block in cleaned(divider).blocks] == ["paragraph"]


def test_the_minimum_is_sixty_four_pixels() -> None:
    small = body_of("https://example.test/team.jpg")
    small[1]["width"], small[1]["height"] = 64, 64
    assert [block.kind for block in cleaned(small).blocks] == ["paragraph"]
    large = body_of("https://example.test/team.jpg")
    large[1]["width"], large[1]["height"] = 80, 80
    assert [block.kind for block in cleaned(large).blocks] == ["paragraph", "image"]


def test_an_avatar_is_dropped_and_the_removal_is_stated() -> None:
    body = cleaned(body_of(AVATARS[0], PHOTOGRAPH))
    assert [block.kind for block in body.blocks] == ["paragraph", "image"]
    assert [(kind, text) for kind, text in body.edits] == [("beacon", AVATARS[0])]


def test_one_photograph_twice_is_one_picture() -> None:
    """A page hands out one file under two crop queries: the second is the same photograph."""
    same = PHOTOGRAPH + "?crop=16.6%2C0%2C66.6%2C100&w=2400"
    body = cleaned(body_of(PHOTOGRAPH, same))
    assert [block.kind for block in body.blocks] == ["paragraph", "image"]
    assert [kind for kind, _ in body.edits] == ["duplicate_picture"]


def test_two_different_photographs_both_print() -> None:
    other = "https://cdn.arstechnica.net/wp-content/uploads/2026/11/another-1152x648.jpg"
    body = cleaned(body_of(PHOTOGRAPH, other))
    assert [block.kind for block in body.blocks] == ["paragraph", "image", "image"]
    assert body.edits == ()
