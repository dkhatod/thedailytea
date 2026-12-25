"""The larger copy a source already offers: a form of the same address, measured before it is used.

A source states one address and often offers more at it: YouTube names a 320x180 still while the
same video id answers 1280x720 and 640x480; a CDN states a 50 px thumbnail in a chain whose last
width directive it will honour; AniList names `cover/medium` beside `cover/large`. None of these is
guessed: the address family says which forms exist, a range read says which answered and at what
size, and the picture states the largest answer that beats what it held.
"""

from __future__ import annotations

import io
from pathlib import Path

import pytest
from PIL import Image

from app.core import matte
from app.curated.facts.pictures import (
    ASK_WIDTH_PX,
    MAX_FORM_PROBES,
    ask_for_width,
    larger_forms,
    lead_picture,
    video_still,
)
from app.services.cutout_store import provenance
from app.services.cutouts import picture_urls
from app.services.picture_passes import DecodePasses
from app.services.picture_sizes import Decoded, _sized, record_quality

STILL = "https://i.ytimg.com/vi/Et2QdfPuBg4/mqdefault.jpg"
MAXRES = STILL.replace("mqdefault", "maxresdefault")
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


class _Model:
    """The tools row the cut-out pass reads, so no model file is needed."""

    model = "an-example-model"
    kind = "photo"
    cut = "portrait"
    max_per_run = 2
    min_px = 400
    peak_mb = 100


def _plate() -> matte.Matte:
    return matte.Matte(
        plate=b"a-plate",
        model=_Model.model,
        kind="photo",
        cut="portrait",
        px_w=1280,
        px_h=720,
        holds_px=1000,
        ramp_px=1.2,
        coverage=0.4,
        box=(0.1, 0.1, 0.9, 0.9),
        figures=(),
        mask="bWFzaw==",
        seconds=0.1,
    )


async def test_the_plate_names_the_form_the_page_prints(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """The address the plate is cut from is the address the payload states.

    A decode reads the form the page will print (`best_form` becomes the payload's url). The
    cut-out pass runs inside that same decode, so it must record THAT address: a plate recorded
    against the thumbnail it came from names a picture the item does not state, the serving route
    answers 404 (`cutouts.served_for`), and the page prints NO PICTURE on a measured lead
    (found on the demo paper, 2026-12-02).
    """
    monkeypatch.setenv("DERIVED_PICTURE_DIR", str(tmp_path))
    monkeypatch.setattr(matte, "choice", lambda **_: (_Model(), None))
    monkeypatch.setattr(matte, "attempt_of", lambda *_a, **_k: matte.CutoutAttempt(_plate(), None))
    answers: dict[str, bytes] = {STILL: png(320, 180), MAXRES: png(1280, 720)}

    async def sized(url: str) -> bytes | None:
        return answers.get(url)

    async def fetch(_url: str) -> Decoded:
        return Decoded(body=png(1280, 720))

    # The two passes `sized_item` runs: the header pass states the larger form, the decode reads it.
    image, _filled = await _sized({"url": STILL}, sized, allowed=1)
    assert image["best_form"]["url"] == MAXRES
    payload, _measured = await record_quality(
        {"image": image}, fetch, limit=1, passes=DecodePasses()
    )
    stated = payload["image"]
    assert stated["url"] == MAXRES, "the page prints the form the decode read"
    cutout = stated["picture_facts"]["cutout"]["url"]
    digest = cutout.removeprefix("/cutouts/").removesuffix(".webp")
    from app.services.cutout_store import CutoutStore

    stored = CutoutStore.at().read(digest)
    assert stored is not None
    record = provenance(stored[1])
    assert record is not None
    assert record.sources == (MAXRES,)
    assert picture_urls([payload]) & set(record.sources), (
        "the plate names no picture this item states: the serving route is a 404"
    )
