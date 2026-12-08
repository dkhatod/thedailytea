"""Shapes4 step 1 (red scaffolding, awaiting the go): one shape fact per picture.

The shape of a picture is a fact about the material, not a layout decision, so it is one
typed value computed in `facts/pictures.py` from facts already measured (`px_w`/`px_h`,
`ink`/`flat`/`edge`) and read by every layout module. Nothing here re-measures a pixel.

These tests are RED at base and until `facts.pictures.shape` exists. They are the plan's
red-first half; the flow readers (exhibit plate, hero gate, cover, divider band) come after
the manager's go, because each touches a file another lane owns.
"""

from __future__ import annotations

import pytest

from app.curated.facts.pictures import PictureBand, shape, sized


def _picture(width: int, height: int, *, ink=None, flat=None, edge=None):
    return sized(
        url="https://example.test/a.jpg",
        width=width,
        height=height,
        ink=ink,
        flat=flat,
        edge=edge,
    )


@pytest.mark.parametrize(
    ("width", "height", "band"),
    [
        (600, 900, PictureBand.PORTRAIT),  # 0.667
        (900, 600, PictureBand.LANDSCAPE),  # 1.5
        (1000, 1000, PictureBand.SQUARE),  # 1.0, inside 0.90..1.11
        (2000, 1000, PictureBand.PANORAMA),  # 2.0 is the panorama floor
        (3200, 400, PictureBand.STRIP),  # 8.0 is the beacon band (`BAND_RATIO`)
        (880, 1000, PictureBand.PORTRAIT),  # 0.88 is below the square floor
        (900, 1000, PictureBand.SQUARE),  # 0.90 is the square floor
        (1110, 1000, PictureBand.SQUARE),  # 1.11 is the square ceiling
        (1111, 1000, PictureBand.LANDSCAPE),  # 1.111 is past it
        (1990, 1000, PictureBand.LANDSCAPE),  # 1.99 is below the panorama floor
        (7990, 1000, PictureBand.PANORAMA),  # 7.99 is below the strip floor
        (8000, 1000, PictureBand.STRIP),  # 8.00 is the strip floor
    ],
)
def test_the_image_band_table_is_the_one_the_owner_accepted(width, height, band) -> None:
    """0.90 / 1.11 / 2.00 / 8.00, one vocabulary for the beacon, the divider and the hero."""
    measured = _picture(width, height)
    assert measured is not None
    assert shape(measured).band is band


@pytest.mark.parametrize(
    ("numbers", "whole"),
    [
        ((0.25, 0.10, 0.05), True),  # ink ≥ 0.2: lettered art, a chart, cover art
        ((0.05, 0.40, 0.20), True),  # edge ≥ 0.12 and flat ≥ 0.35: drawn, still ground
        ((0.10, 0.20, 0.30), False),  # edges and no still ground: a photograph
        ((0.60, 0.98, 0.001), True),  # near-extreme ink, even in a flat field (approved rule)
        ((0.19, 0.34, 0.11), False),  # just under both arms: a photograph
    ],
)
def test_whole_is_the_rule_the_judge_scored(numbers, whole) -> None:
    measured = _picture(800, 600, ink=numbers[0], flat=numbers[1], edge=numbers[2])
    assert measured is not None
    assert shape(measured).whole is whole


@pytest.mark.parametrize(
    ("numbers", "card"),
    [
        ((0.12, 0.62, 0.18), True),  # sparse text on a flat colour ground
        ((0.25, 0.10, 0.05), False),  # lettering, but no flat ground
        ((0.60, 0.98, 0.001), False),  # full-frame ink, not a card
        ((0.05, 0.40, 0.20), False),  # drawn still ground, not flat enough
    ],
)
def test_a_card_is_text_on_a_flat_colour_ground(numbers, card) -> None:
    """Fronts8 reads one FACTS verdict: a still with words on a flat colour ground.

    The flow must not keep its own flat/ink thresholds (OakNova's design review); the
    numbers are measured once at ingest and this verdict travels on `PictureShape`.
    """
    measured = _picture(800, 600, ink=numbers[0], flat=numbers[1], edge=numbers[2])
    assert measured is not None
    assert shape(measured).card is card


def test_a_picture_with_no_numbers_is_unmeasured_and_never_guessed() -> None:
    """No ink, no whole: the frame reader must say it does not know, not guess a photograph."""
    measured = _picture(800, 600)
    assert measured is not None
    measured_shape = shape(measured)
    assert measured_shape.whole is False
    assert measured_shape.unmeasured is True
    assert measured_shape.card is False


def test_a_derived_video_still_states_its_band_and_no_whole() -> None:
    """The derived 16:9 form has no payload of its own, so its shape carries no numbers."""
    measured = sized(url="https://i.ytimg.com/vi/abc/hqdefault.jpg", width=480, height=360)
    assert measured is not None
    measured_shape = shape(measured)
    assert measured_shape.band is PictureBand.LANDSCAPE
    assert measured_shape.unmeasured is True


def test_the_shape_needs_a_stated_size_and_says_so_when_it_has_none() -> None:
    measured = sized(url="https://example.test/a.jpg")
    assert measured is not None
    measured_shape = shape(measured)
    assert measured_shape.band is None
    assert measured_shape.stated is False
