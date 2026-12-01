"""The picture floors and the size ladder, as the owner accepted them on 1 December 2026.

Style data, not code: a kind's sharpness floor, a kind refused as a lead whatever its sharpness, and
the rungs a picture's own pixels earn. Every number here was measured on the 13 real corpus days
(3 688 items, 806 decoded) and shown to the owner on a review page before it landed; this test is
the page's frozen claim.
"""

from __future__ import annotations

import pytest

from app.curated.styles import load_style


def _floors():
    style = load_style()
    assert style.picture_floors is not None, "the house style states the picture floors"
    return style.picture_floors


def test_the_accepted_sharpness_floors() -> None:
    floors = _floors()
    assert floors.floor_for("photograph").min_sharpness == pytest.approx(0.80)
    assert floors.floor_for("video still").min_sharpness == pytest.approx(0.50)
    assert floors.floor_for("key art").min_sharpness == pytest.approx(0.45)
    assert floors.floor_for("title_card").min_sharpness == pytest.approx(0.35)
    # Every floor names the measurement it came from: a row without its note is a taste.
    for row in floors.kinds:
        assert row.veto_as_lead or row.note


def test_an_avatar_is_refused_as_a_lead_by_kind_not_by_sharpness() -> None:
    avatar = _floors().floor_for("avatar_or_logo")
    assert avatar is not None
    assert avatar.veto_as_lead is True
    assert avatar.min_sharpness is None


def test_a_kind_the_style_does_not_state_is_not_refused() -> None:
    assert _floors().floor_for("a kind nobody drew") is None


def test_an_anilist_cover_earns_a_column_and_never_a_page() -> None:
    """460x652 is every AniList cover's ceiling: extraLarge is absent (404 on four forms)."""
    floors = _floors()
    cover = floors.rung_for(652, 460)
    assert cover is not None and cover.rung == "column_figure"
    assert floors.rung_for(652, 460).long_edge_px == 600, "it must not reach the 1000 px half page"


def test_an_enlarged_cover_earns_the_full_bleed_rung() -> None:
    floors = _floors()
    enlarged = floors.rung_for(1840, 1304)
    assert enlarged is not None and enlarged.rung == "full_bleed"


def test_a_picture_below_every_rung_earns_none() -> None:
    assert _floors().rung_for(200, 150) is None
