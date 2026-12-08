"""A still that must print whole offers the shape of the whole picture."""

import pytest

from app.curated.flow.stills import Still, envelope_aspect, survives


@pytest.mark.parametrize("native", [(1280, 720), (1200, 800)])
def test_lettered_picture_offers_its_full_frame(native: tuple[int, int]) -> None:
    still = Still(
        url="https://example.com/still.jpg",
        native_px=native,
        sharpness=None,
        focus=(0.5, 0.5),
        lettering=True,
        trusted=True,
        envelope=(0.0, 0.19, 1.0, 0.81),
    )
    assert envelope_aspect(still) == pytest.approx(native[0] / native[1])
    assert survives((0, 0, *native), still, 1.01)


def test_crop_eligible_picture_still_offers_its_subject_envelope() -> None:
    still = Still(
        url="https://example.com/still.jpg",
        native_px=(1200, 800),
        sharpness=None,
        focus=(0.5, 0.5),
        lettering=False,
        trusted=True,
        envelope=(0.0, 0.25, 1.0, 0.75),
    )
    assert envelope_aspect(still) == pytest.approx(3.0)
