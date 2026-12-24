"""Measured terminal-page holes drive the page-end negotiation on stated geometry.

GAP-18: the band and page-end proofs read whichever hole a fixture happened to leave. The
measured-hole fixture takes a requested free share, varies a final paragraph within bounded
attempts, and measures the result from the real composed page. These witnesses prove a band and
a stated-air ending on the same geometry, the band threshold on three sides, the phone frame,
and a clear refusal when the requested share is infeasible.
"""

from __future__ import annotations

import pytest

from app.curated.styles import load_style
from tests.curated_hole_fixtures import BAND_GROUPS, HoleInfeasible, measured_hole
from tests.test_curated_edition_shape import _one_page_cap

STYLE = load_style()


def _with_min_share(style, value: float):
    shape = style.pages.shape("long").model_copy(update={"band_min_share": value})
    return style.model_copy(
        update={"pages": style.pages.model_copy(update={"shapes": {"long": shape}})}
    )


def _bands_on(hole) -> list:
    page = next(one for one in hole.paper.pages if one.n == hole.page)
    return [
        primitive
        for primitive in page.primitives
        if (primitive.group_id or "").startswith(BAND_GROUPS)
    ]


def _reasons(hole, code: str) -> list:
    return [
        one
        for one in hole.paper.findings
        if one.code == code and one.params.get("page") == hole.page
    ]


def test_a_measured_30_percent_hole_prints_a_band_without_lowering_the_threshold() -> None:
    base = _one_page_cap(STYLE)
    shipped = base.pages.shape("long").band_min_share
    assert shipped == STYLE.pages.shape("long").band_min_share == 0.18
    hole = measured_hole(style=base, frame_id="a4", free_share=0.30, tolerance=0.01, spares=3)

    assert hole.requested == 0.30
    assert abs(hole.achieved - 0.30) <= 0.01, hole
    assert hole.style.pages.shape("long").band_min_share == shipped
    chosen = [
        one
        for one in _reasons(hole, "page_end.band_form")
        if one.params.get("cause") == "chosen" and one.params.get("item") == hole.story
    ]
    assert chosen, [one.params for one in _reasons(hole, "page_end.band_form")]
    assert chosen[0].params["hole_share"] == round(hole.achieved, 3)
    assert chosen[0].params["form"] in {"rows", "briefs", "spotlight"}
    bands = _bands_on(hole)
    assert bands, "the band the engine chose prints on the measured hole"
    assert {primitive.item_id for primitive in bands if primitive.item_id} <= {
        f"m{index}" for index in range(3)
    }, "the band spends the More spares, not material from the page"


def test_the_same_measured_hole_sets_its_coda_in_the_calm_field_without_supply() -> None:
    base = _one_page_cap(STYLE)
    supplied = measured_hole(style=base, frame_id="a4", free_share=0.30, tolerance=0.01, spares=3)
    withheld = measured_hole(style=base, frame_id="a4", free_share=0.30, tolerance=0.01, spares=0)

    assert abs(withheld.achieved - supplied.achieved) <= 1e-9, (
        "supply is controlled independently of the page geometry"
    )
    assert _bands_on(supplied)
    assert not _bands_on(withheld), "no band is fabricated when no spare is eligible"
    refused = [
        one
        for one in _reasons(withheld, "page_end.band_rationed")
        if one.params.get("cause") in {"no_form_fits", "no_material"}
    ]
    assert refused, [one.params for one in _reasons(withheld, "page_end.band_form")]
    page = next(one for one in withheld.paper.pages if one.n == withheld.page)
    tail = next(
        one
        for one in page.primitives
        if one.item_id == withheld.story and (one.group_id or "") == "tail"
    )
    body_bottom = max(
        one.y_px + one.h_px
        for one in page.primitives
        if one.item_id == withheld.story and (one.group_id or "").startswith("body:")
    )
    assert tail.y_px > body_bottom + 10 + tail.h_px, (
        "with no band the coda sets in the calm field instead of hanging under the mark"
    )


def test_band_min_share_refuses_just_below_and_accepts_at_and_above() -> None:
    base = _one_page_cap(STYLE)
    measured = measured_hole(style=base, frame_id="a4", free_share=0.30, tolerance=0.01)
    share = measured.achieved
    assert share > base.pages.shape("long").band_min_share, "the threshold is never lowered"

    below = measured_hole(
        style=_with_min_share(base, share + 0.01),
        frame_id="a4",
        free_share=0.30,
        tolerance=0.01,
    )
    at = measured_hole(
        style=_with_min_share(base, share), frame_id="a4", free_share=0.30, tolerance=0.01
    )
    above = measured_hole(
        style=_with_min_share(base, share - 0.01),
        frame_id="a4",
        free_share=0.30,
        tolerance=0.01,
    )
    for hole, threshold in ((below, share + 0.01), (at, share), (above, share - 0.01)):
        assert abs(hole.achieved - share) <= 1e-9
        assert hole.style.pages.shape("long").band_min_share == threshold >= 0.18

    assert not _bands_on(below), "a hole just under the threshold prints no band"
    refused = [
        one
        for one in _reasons(below, "page_end.band_rationed")
        if one.params.get("cause") == "hole_too_small"
    ]
    assert refused and refused[0].params["band_min_share"] == share + 0.01
    assert _bands_on(at), "a hole at the threshold bids"
    assert _bands_on(above), "a hole just over the threshold bids"
    for hole in (at, above):
        assert any(
            one.params.get("cause") == "chosen" for one in _reasons(hole, "page_end.band_form")
        )


def test_the_other_frame_measures_and_prints_its_own_band() -> None:
    base = _one_page_cap(STYLE)
    hole = measured_hole(style=base, frame_id="phone", free_share=0.30, tolerance=0.01, spares=3)
    assert abs(hole.achieved - 0.30) <= 0.01, hole
    assert hole.style.pages.shape("long").band_min_share == 0.18
    assert hole.frame_id == "phone"
    assert _bands_on(hole), "the phone's measured hole takes a band from the same rows"
    assert any(
        one.params.get("cause") == "chosen" and one.params.get("item") == hole.story
        for one in _reasons(hole, "page_end.band_form")
    )


def test_an_infeasible_30_percent_request_fails_clearly() -> None:
    base = _one_page_cap(STYLE)
    with pytest.raises(HoleInfeasible) as caught:
        measured_hole(
            style=base,
            frame_id="a4",
            free_share=0.30,
            tolerance=0.001,
            spares=3,
            max_attempts=8,
        )
    refused = caught.value
    assert refused.requested == 0.30
    assert refused.tolerance == 0.001
    assert refused.frame_id == "a4"
    assert abs(refused.closest - 0.30) > 0.001
    assert 1 <= len(refused.attempts) <= 8
    message = str(refused)
    assert "0.300" in message and "±0.001" in message
    assert "closest measured" in message and "bounded attempt" in message
    assert base.pages.shape("long").band_min_share == 0.18
