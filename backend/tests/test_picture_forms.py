"""The larger copy a source already offers: a form of the same address, measured before it is used.

A source states one address and often offers more at it: YouTube names a 320x180 still while the
same video id answers 1280x720 and 640x480; a CDN states a 50 px thumbnail in a chain whose last
width directive it will honour; AniList names `cover/medium` beside `cover/large`. None of these is
guessed: the address family says which forms exist, a range read says which answered and at what
size, and the picture states the largest answer that beats what it held.
"""

from __future__ import annotations

import io

from PIL import Image

from app.curated.facts.pictures import (
    ASK_WIDTH_PX,
    MAX_FORM_PROBES,
    ask_for_width,
    larger_forms,
    lead_picture,
    video_still,
)
from app.services.picture_sizes import _sized

STILL = "https://i.ytimg.com/vi/Et2QdfPuBg4/mqdefault.jpg"
CNN = (
    "https://media.cnn.com/api/v1/images/stellar/prod/2000083-3147-r-v1-ps2560x1440.jpg"
    "?c=16x9&q=h_270,w_480,c_fill/c_thumb,g_face,w_50"
)
ANILIST = "https://s4.anilist.co/file/anilistcdn/media/anime/cover/medium/bx195516-MJpUZlOberqH.jpg"
PLAIN = "https://example.test/photos/a-ferry.jpg"


def png(width: int, height: int) -> bytes:
    buffer = io.BytesIO()
    Image.new("RGB", (width, height), (40, 90, 160)).save(buffer, format="PNG")
    return buffer.getvalue()


def test_youtube_states_its_own_larger_still_forms() -> None:
    forms = larger_forms(STILL)
    assert forms[0].endswith("/maxresdefault.jpg")
    assert forms[1].endswith("/sddefault.jpg")
    assert "/mqdefault.jpg" not in " ".join(forms), "the form we hold is not a candidate"


def test_a_cdn_width_directive_is_asked_for_a_bigger_copy() -> None:
    forms = larger_forms(CNN)
    assert forms, "CNN's 50 px thumbnail states a 2 560 px original in its own address"
    assert forms[0].endswith(f"w_{ASK_WIDTH_PX}")
    assert ",w_50" not in forms[0], "only the last directive is rewritten"


def test_anilist_offers_its_large_cover() -> None:
    assert larger_forms(ANILIST) == (ANILIST.replace("/cover/medium/", "/cover/large/"),)


def test_an_address_family_that_states_nothing_is_not_invented() -> None:
    assert larger_forms(PLAIN) == ()
    assert larger_forms(None) == ()
    assert ask_for_width(PLAIN) is None


def test_a_directive_already_at_the_wanted_width_is_not_rewritten() -> None:
    wide = CNN.replace("w_50", f"w_{ASK_WIDTH_PX}")
    assert ask_for_width(wide) is None


async def test_a_probe_states_the_largest_form_that_answered() -> None:
    answers = {STILL: png(320, 180), STILL.replace("mqdefault", "maxresdefault"): png(1280, 720)}

    async def fetch(url: str) -> bytes | None:
        return answers.get(url)

    picture, filled = await _sized({"url": STILL}, fetch, allowed=1)
    assert filled is True
    assert picture["best_form"] == {
        "url": STILL.replace("mqdefault", "maxresdefault"),
        "width": 1280,
        "height": 720,
    }
    stated = lead_picture({"image": {"url": picture["url"], **picture}})
    assert stated is not None
    assert (stated.url or "").endswith("maxresdefault.jpg")
    assert (stated.facts.capacity.px_w, stated.facts.capacity.px_h) == (1280, 720)
    assert stated.facts.capacity.px_source == "header"


async def test_a_missing_largest_form_falls_to_the_next_one() -> None:
    answers = {
        STILL: png(320, 180),
        STILL.replace("mqdefault", "maxresdefault"): None,
        STILL.replace("mqdefault", "sddefault"): png(640, 480),
    }

    async def fetch(url: str) -> bytes | None:
        return answers.get(url)

    picture, _ = await _sized({"url": STILL}, fetch, allowed=1)
    assert picture["best_form"]["url"].endswith("sddefault.jpg")
    assert (picture["best_form"]["width"], picture["best_form"]["height"]) == (640, 480)


async def test_a_form_no_larger_than_what_we_hold_is_not_an_upgrade() -> None:
    async def fetch(url: str) -> bytes | None:
        return png(100, 100) if "maxres" in url else png(320, 180)

    picture, _ = await _sized({"url": STILL}, fetch, allowed=1)
    assert "best_form" not in picture


async def test_a_probe_costs_at_most_its_stated_reads() -> None:
    asked: list[str] = []

    async def fetch(url: str) -> bytes | None:
        asked.append(url)
        return None

    await _sized({"url": STILL}, fetch, allowed=1)
    assert len(asked) == MAX_FORM_PROBES + 1, "its own address, then the bounded forms"


async def test_an_address_with_no_family_costs_one_read() -> None:
    asked: list[str] = []

    async def fetch(url: str) -> bytes | None:
        asked.append(url)
        return png(800, 600)

    picture, _ = await _sized({"url": PLAIN}, fetch, allowed=1)
    assert asked == [PLAIN]
    assert "best_form" not in picture


def test_the_upgrade_reaches_the_video_adapter_as_a_16_by_9_still() -> None:
    payload = {
        "image": {
            "url": STILL,
            "width": 320,
            "height": 180,
            "best_form": {
                "url": STILL.replace("mqdefault", "maxresdefault"),
                "width": 1280,
                "height": 720,
            },
        },
        "video": {"id": "Et2QdfPuBg4"},
    }
    picture = video_still(payload, payload["video"])
    assert picture is not None
    assert picture.kind == "video still"
    assert (picture.url or "").endswith("maxresdefault.jpg")
    assert (picture.facts.capacity.px_w, picture.facts.capacity.px_h) == (1280, 720)


async def test_a_form_that_answers_nothing_is_recorded_not_guessed() -> None:
    """D187 (step 3): a published form whose read states no size is recorded absent.

    The facts drop it (the page never prints a file that is not there) and keep it, so the plate
    that falls back to a bigger size states `rendition.fallback {from, to, status}`.
    """
    answers = {
        STILL.replace("mqdefault", "maxresdefault"): png(1280, 720),
        STILL.replace("mqdefault", "sddefault"): None,
    }

    async def fetch(url: str) -> bytes | None:
        return answers.get(url)

    picture, _filled = await _sized({"url": STILL}, fetch, allowed=1)
    assert picture["forms_absent"] == [STILL.replace("mqdefault", "sddefault")]
    assert picture["best_form"]["url"] == STILL.replace("mqdefault", "maxresdefault")
