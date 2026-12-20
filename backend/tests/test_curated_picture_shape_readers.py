"""The readers of the one shape fact: a plate, a cover, the beacon, a hero gate.

Red first (DK0471). Each test names the reader that must ask `Picture.shape` instead of
deriving its own ratio, and the reader's answer is read from the plan primitives, not from
the model field that is supposed to produce them.
"""

from __future__ import annotations

from functools import cache

import pytest

from app.curated.contracts.common import SCHEMA_VERSION, Reason
from app.curated.contracts.facts import Picture, PictureBand, is_beacon
from app.curated.facts.pictures import shape, sized
from app.curated.flow.block_parts import Part
from app.curated.flow.book import compose, cuts_for
from app.curated.flow.exhibit import FRAMES, Exhibit, plate
from app.curated.flow.furniture.cover import _picture_block, cover_page
from app.curated.flow.picture_frame import CROP_BUDGET, crop_spent
from app.curated.styles import load_style
from app.curated.typeset import Cut, load_cut
from tests.curated_fixture import load_facts
from tests.test_curated_critic_fixture import editorial_of, facts_of

STYLE = load_style()
FRAME = next(one for one in STYLE.frames if one.frame_id == "a4")


@cache
def cuts() -> dict[str, Cut]:
    return {font.metrics_id: load_cut(font.metrics_id) for font in STYLE.fonts.values()}


def _picture(url: str, width: int, height: int, *, numbers=None) -> Picture:
    ink, flat, edge = numbers or (None, None, None)
    measured = sized(url=url, width=width, height=height, ink=ink, flat=flat, edge=edge)
    assert measured is not None
    return measured


def _plate(*pictures: Picture) -> tuple[list[Part], int]:
    exhibit = Exhibit("story", tuple(f"item-{n}" for n in range(FRAMES)), tuple(pictures))
    return plate(STYLE, cuts(), exhibit, FRAME.content_px)


def test_a_lettered_picture_gets_a_frame_of_its_own_aspect_and_a_mat() -> None:
    """A 3:4 poster is never cropped to a landscape slit: its frame is its own shape."""
    lettered = _picture("https://example.test/poster.jpg", 600, 900, numbers=(0.30, 0.10, 0.10))
    photo = _picture("https://example.test/a.jpg", 1200, 800, numbers=(0.10, 0.20, 0.30))
    parts, _ = _plate(lettered, photo, photo)

    drawn = [part for part in parts if part.type == "picture"]
    anchor = drawn[0]
    # 422 px wide at 3:4, whole: 633 px tall, not the old 560 px clamp.
    assert (anchor.w_px, anchor.height_px) == (386, 579)
    assert crop_spent(lettered, anchor.w_px, anchor.height_px) == 0.0

    # Shapes7 re-pin: the mat states its own palette slot, not `soft`. The eye review found
    # `soft` printed as muted ink — a dark slab — so DK0471 gives the mount a pale tone.
    # A mat-tone box stands under it, at the frame's own box: the tint a crop would hide.
    mats = [part for part in parts if part.type == "rule" and part.tone == "mat"]
    assert len(mats) == 1
    assert (mats[0].x_px, mats[0].y_px) == (0, 0)
    assert (mats[0].w_px, mats[0].height_px) == (422, 615)

    # The frame states why: picture_whole, with the band, the aspect and the crop it spent.
    assert anchor.finding is not None
    assert anchor.finding.code == "picture_whole"
    assert anchor.finding.params["band"] == "portrait"
    assert anchor.finding.params["crop"] == 0.0


def test_a_photograph_spends_at_most_the_crop_budget_on_either_axis() -> None:
    """No shape is cropped deeper than 12% a side: a 2.5:1 panorama is a band, not a slit."""
    for width, height in ((1200, 800), (2500, 1000), (600, 800), (900, 1600), (1000, 1000)):
        photo = _picture(
            f"https://example.test/{width}x{height}.jpg", width, height, numbers=(0.10, 0.20, 0.30)
        )
        parts, _ = _plate(photo, photo, photo)
        for part in (one for one in parts if one.type == "picture"):
            spent = crop_spent(photo, part.w_px, part.height_px)
            assert spent <= CROP_BUDGET, (width, height, part.w_px, part.height_px, spent)
            assert part.finding is not None
            assert part.finding.code == "picture_frame"
            assert float(part.finding.params["crop"]) <= CROP_BUDGET


def test_a_strip_is_the_beacon_band_and_nothing_repeats_the_ratio() -> None:
    """One vocabulary: 8.00 is the strip, and `is_beacon` reads it, not a second copy."""
    strip = _picture("https://example.test/rule.jpg", 8000, 1000, numbers=(0.1, 0.2, 0.3))
    nearly = _picture("https://example.test/banner.jpg", 7990, 1000, numbers=(0.1, 0.2, 0.3))
    assert shape(strip).band is PictureBand.STRIP
    assert shape(nearly).band is PictureBand.PANORAMA
    assert is_beacon(strip.url, width=strip.px_w, height=strip.px_h) is True
    assert is_beacon(nearly.url, width=nearly.px_w, height=nearly.px_h) is False


def test_a_whole_picture_outranks_the_cover_band() -> None:
    """A square lettered lead takes the cover's own-shape slot; a photograph takes the band."""
    facts = load_facts()
    lead = next(iter(facts.values()))
    whole = _picture("https://example.test/cover-art.jpg", 900, 900, numbers=(0.30, 0.10, 0.10))
    photo = _picture("https://example.test/cover-photo.jpg", 900, 900, numbers=(0.10, 0.20, 0.30))
    whole_lead = lead.model_copy(update={"picture": whole})
    photo_lead = lead.model_copy(update={"picture": photo})
    assert _picture_block(STYLE, whole_lead)[0] == "cover-picture-portrait"
    assert _picture_block(STYLE, photo_lead)[0] == "cover-picture"


def test_the_cover_picture_choice_travels_into_the_page_as_a_reason() -> None:
    """A picture's cover slot is a choice, so the printed plate states band and aspect.

    Read from the page primitive, not from the chooser's return value: a reason that never
    reaches the page is a hidden decision. The page's own fit finding stays intact.
    """
    picture = _picture("https://example.test/cover.jpg", 900, 900, numbers=(0.30, 0.10, 0.10))
    facts = {
        item_id: facts_of(item_id).model_copy(update={"schema_version": SCHEMA_VERSION})
        for item_id in ("a1", "a2", "a3")
    }
    facts["a1"] = facts["a1"].model_copy(update={"picture": picture})
    plan = editorial_of(features={"a1": "full", "a2": "preview", "a3": "preview"}).model_copy(
        update={"schema_version": SCHEMA_VERSION}
    )
    cuts = cuts_for(STYLE)
    reasons: list[Reason] = []
    page = cover_page(
        STYLE, plan, facts, cuts, FRAME, refs={"a2": 2, "a3": 3}, picture_reasons=reasons
    )

    plates = [
        part for part in page.primitives if part.type == "picture" and part.src == picture.url
    ]
    assert len(plates) == 1
    assert len(reasons) == 1, reasons
    finding = reasons[0]
    assert finding.code == "cover.picture_choice"
    assert finding.params["band"] == "square"
    assert finding.params["block"] == "cover-picture-portrait"
    assert finding.params["whole"] is True

    composed = compose(style=STYLE, plan=plan, facts=facts, cuts=cuts, frame_id=FRAME.frame_id)
    assert [one for one in composed.findings if one.code == "cover.picture_choice"] == reasons


def test_an_unmeasured_picture_is_never_guessed_and_is_framed_whole() -> None:
    """SVG or undecodable art states no numbers: never crop what the engine cannot see."""
    unknown = _picture("https://example.test/chart.svg", 800, 600)
    measured = shape(unknown)
    assert measured.whole is False
    assert measured.unmeasured is True
    parts, _ = _plate(unknown, unknown, unknown)
    drawn = [part for part in parts if part.type == "picture"]
    assert drawn[0].finding is not None
    assert drawn[0].finding.code == "picture.unmeasured"
    for part in drawn:
        assert crop_spent(unknown, part.w_px, part.height_px) <= 0.01  # rounding only


def test_a_picture_with_no_size_states_no_band() -> None:
    """Nothing guesses a measurement: no pixels, no band, and the shape says so."""
    measured = sized(url="https://example.test/a.jpg")
    assert measured is not None
    assert shape(measured).band is None
    assert shape(measured).stated is False


@pytest.mark.parametrize(("width", "height"), [(1200, 800), (2500, 1000), (600, 900)])
def test_the_frame_height_is_the_picture_s_own_aspect(width: int, height: int) -> None:
    """The plate draws every frame at the picture's aspect: the shape chooses the frame."""
    from app.curated.flow.picture_frame import frame_height

    picture = _picture(f"https://example.test/{width}.jpg", width, height)
    for frame_width in (422, 212, 128):
        assert frame_height(STYLE, picture, frame_width) == round(frame_width * height / width)
