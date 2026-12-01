"""The palette states the tones a page can print: a vivid, a deep, and a white sweep.

ADR-0113 §1: a picture lends a page two tones of one hue. The existing `night`, `accent`
and `ink` are the round-3 look and their bytes must not move; this test is the oracle that
they did not, beside the two tones the accent resolver reads.
"""

from __future__ import annotations

from io import BytesIO
from pathlib import Path

from app.core.picture_quality import _contrast_hex, _hex_rgb, _oklch, measure

ASSETS = (
    Path(__file__).resolve().parents[2]
    / "harness-local/agent-workflow/evidence/news-study/study/img"
)

#: The eye study's two leads, at 100 % in `harness-local/review/eye-2026-12-01/`.
MERCEDES = "a5e46f9c253b.jpg"  # a car interior, a wide low-chroma blue sky through the glass
VERGE = "1cf10eb0cea4.jpg"  # the Verge's acid-yellow illustration

#: The house paper's tone, the ground the deep accent is solved against.
PAPER = "#f6f2e9"


def measured(name: str):
    """The saved bytes of one eye-study picture, measured by the real desk."""
    path = ASSETS / name
    assert path.exists(), name
    quality = measure(path.read_bytes())
    assert quality is not None, name
    return quality


def sweep() -> bytes:
    """A product shot on a white sweep: a small red object on white paper."""
    from PIL import Image

    image = Image.new("RGB", (240, 160), (252, 252, 250))
    for x in range(90, 150):
        for y in range(60, 110):
            image.putpixel((x, y), (196, 32, 28))
    out = BytesIO()
    image.save(out, format="PNG")
    return out.getvalue()


def test_the_round_three_tones_do_not_move() -> None:
    """`night`, `accent` and `ink` are the look's bytes, and widening does not repaint them."""
    mercedes = measured(MERCEDES).palette
    assert (mercedes["night"], mercedes["accent"], mercedes["ink"]) == (
        "#09122d",
        "#6495d3",
        "#f0f2f4",
    )
    verge = measured(VERGE).palette
    assert (verge["night"], verge["accent"], verge["ink"]) == (
        "#1f2212",
        "#dafc40",
        "#f3f4f0",
    )


def test_a_neon_illustration_states_a_vivid_and_a_deep_tone() -> None:
    """One hue, two tones: the swatch as printed, and the same hue that clears 4.5:1 on paper."""
    palette = measured(VERGE).palette
    assert palette["vivid_source"], "the acid yellow is the strongest chromatic swatch"
    vivid, deep = str(palette["vivid"]), str(palette["deep"])
    assert _contrast_hex(deep, PAPER) >= 4.5, deep
    assert abs(_oklch(_hex_rgb(deep))[2] - _oklch(_hex_rgb(vivid))[2]) < 30.0, (vivid, deep)
    source_hue = _oklch(_hex_rgb(str(palette["vivid_source"])))[2]
    assert abs(source_hue - float(palette["vivid_hue"])) < 0.5


def test_a_sky_does_not_vote() -> None:
    """A large low-chroma blue in the upper third is sky: the frame states no accent tone."""
    palette = measured(MERCEDES).palette
    assert "vivid" not in palette and "deep" not in palette, palette
    assert float(palette["sky_share"]) >= 0.12, palette


def test_a_white_sweep_states_its_share() -> None:
    """A product shot on a white ground states it, so a page may multiply it onto the paper."""
    quality = measure(sweep())
    assert quality is not None
    assert float(quality.palette["white_share"]) >= 0.4, quality.palette
    assert float(measured(VERGE).palette["white_share"]) < 0.4


def test_tones_for_states_the_two_tones_of_one_hue() -> None:
    """The resolver reuses one arithmetic: a hex in, its vivid and its deep out."""
    from app.core.picture_quality import tones_for

    vivid, deep = tones_for("#6a96cd")
    assert _contrast_hex(deep, PAPER) >= 4.5
    assert _oklch(_hex_rgb(vivid))[1] > _oklch(_hex_rgb("#6a96cd"))[1]
