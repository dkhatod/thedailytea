"""A shot is a fact: the picture offers it, the layout asks, and the choice states why (ADR-0116).

The shot list is derived from the picture's own measurements — subject, lettering, detail centre,
quiet region — so every test here states facts and reads boxes, never pixels. The camera operator's
rules are `ShotRules` rows, so a test changes a row and the framing changes with no code.
"""

from __future__ import annotations

import pytest

from app.curated.contracts.picture_crop_rules import ExhibitRules, PictureCropRules, ShotRules
from app.curated.contracts.picture_facts import of
from app.curated.contracts.shots import (
    PREFER,
    Ask,
    ask,
    kept_share,
    offer,
    offers,
)
from app.curated.facts.pictures import sized

PORTRAIT = [0.30, 0.12, 0.66, 0.78]
"""A standing figure, a fifth of the frame's width, in the middle: what a camera frames."""


def picture(
    *,
    subject: list[float] | None = PORTRAIT,
    kind: str | None = None,
    size: tuple[int, int] = (1600, 1000),
    words: list[list[float]] | None = None,
    quiet: list[float] | None = None,
    focus: tuple[float, float] | None = (0.5, 0.5),
):
    one = sized(
        url="https://example.test/figure.jpg",
        width=size[0],
        height=size[1],
        kind=kind,
        focus_x=focus[0] if focus else None,
        focus_y=focus[1] if focus else None,
        subject=None
        if subject is None
        else {
            "box": subject,
            "coverage": 0.2,
            "source": "subject.mask.u2netp",
            "figures": [{"box": subject, "coverage": 0.2}],
            "count": 1,
        },
        baked_text=words,
    )
    assert one is not None
    if quiet is None:
        return one
    from app.curated.contracts.picture_facts import PictureQuietRegion

    capacity = of(one).capacity.model_copy(
        update={
            "quiet_region": PictureQuietRegion.model_validate(
                {
                    "share": (quiet[2] - quiet[0]) * (quiet[3] - quiet[1]),
                    "box": quiet,
                    "luma": 0.7,
                }
            )
        }
    )
    return one.model_copy(update={"facts": of(one).model_copy(update={"capacity": capacity})})


def names(one) -> list[str]:
    return [shot.name for shot in offers(one)]


def test_a_trusted_figure_offers_the_camera_s_shot_list() -> None:
    assert names(picture()) == ["wide", "medium", "close", "band"]


def test_an_untrusted_mark_offers_no_invented_close_up() -> None:
    """ADR-0116 §5: a screenshot or a logotype never offers a close the mask cannot place."""
    assert names(picture(kind="screenshot")) == ["wide"]


def test_a_lettered_picture_offers_a_detail_on_its_largest_word() -> None:
    """The detail is a stated word's box: what a caption points at, never an invented eye."""
    one = picture(
        kind="screenshot",
        words=[[0.10, 0.10, 0.50, 0.16], [0.10, 0.20, 0.34, 0.26]],
    )
    detail = offer(one, "detail")
    assert detail is not None
    assert detail.basis == "lettering"
    assert detail.box == pytest.approx((0.10, 0.10, 0.50, 0.16))


def test_a_quiet_region_is_offered_as_the_shot_type_may_stand_on() -> None:
    quiet = offer(picture(quiet=[0.05, 0.55, 0.95, 0.90]), "quiet")
    assert quiet is not None
    assert quiet.basis == "quiet"
    assert quiet.box == pytest.approx((0.05, 0.55, 0.95, 0.90))


def test_the_medium_shot_puts_the_subject_s_top_a_third_down_the_frame() -> None:
    """The camera operator's headroom, as a row: `eye_line` is where the subject starts."""
    medium = offer(picture(subject=[0.30, 0.40, 0.66, 0.75]), "medium")
    assert medium is not None
    _x0, y0, _x1, y1 = medium.box
    top_share = (0.40 - y0) / (y1 - y0)
    assert top_share == pytest.approx(ShotRules().eye_line, abs=0.02)
    # And it keeps the whole subject: a shot that frames a figure never cuts it.
    assert medium.kept == 1.0


def test_a_figure_at_the_frame_s_edge_keeps_the_air_it_can_and_never_loses_the_figure() -> None:
    """A figure against the top edge has no headroom to give; it is never amputated for one."""
    edge = picture(subject=[0.30, 0.0, 0.66, 0.55])
    close = offer(edge, "close")
    assert close is not None
    assert close.kept == 1.0
    assert close.box[1] == pytest.approx(0.0)
    assert close.reason is None


def test_the_ask_takes_the_shot_s_own_aspect_unless_the_box_fills_it() -> None:
    one = picture()
    loose = ask(one, Ask(aspect=4 / 5, prefer=("close",)))
    assert loose.shot.name == "close"
    assert loose.aspect == pytest.approx(loose.shot.aspect)
    filled = ask(one, Ask(aspect=4 / 5, prefer=("close",), fill=True, shift=True))
    assert filled.aspect == pytest.approx(4 / 5)
    assert filled.reasons[-1].code == "shot.chosen"
    assert filled.reasons[-1].params["fill"] is True


def test_a_fill_box_that_would_cut_the_subject_is_refused_by_name() -> None:
    """A 342 x 643 hole from a landscape frame cuts a wide subject: the close shot refuses it."""
    choice = ask(
        picture(subject=[0.05, 0.30, 0.95, 0.70]),
        Ask(aspect=342 / 643, prefer=("close", "medium"), fill=True, shift=True),
    )
    refused = [one for one in choice.reasons if one.code == "shot.refused"]
    assert [one.params["name"] for one in refused] == ["close", "medium"]
    assert {one.params["cause"] for one in refused} == {"subject_cut"}
    assert choice.shot.name == "wide"
    assert choice.reasons[-1].params.get("fallback") is True


def test_a_centred_host_cannot_draw_an_off_centre_shot_and_says_which_it_could_not() -> None:
    """A detail plate's `cover` crop is centred: a `fill` ask refuses the preference by name."""
    choice = ask(
        picture(subject=[0.10, 0.10, 0.40, 0.90]),
        Ask(aspect=4 / 5, prefer=("close", "medium"), fill=True),
    )
    refused = [one for one in choice.reasons if one.code == "shot.refused"]
    assert [one.params["name"] for one in refused] == ["close", "medium"]
    assert {one.params["cause"] for one in refused} == {"cannot_place"}
    assert choice.reasons[-1].code == "shot.chosen"


def test_the_pixels_decide_what_a_shot_may_print_at() -> None:
    """A 320 px still cannot hold a 600 px box at 2x: the shot is refused at that size."""
    still = picture(size=(320, 180), subject=[0.30, 0.20, 0.60, 0.80])
    choice = ask(
        still,
        Ask(
            aspect=600 / 340,
            prefer=("medium", "wide"),
            px=(600, 340),
            density=2.0,
            fill=True,
            shift=True,
        ),
    )
    causes = [one.params.get("cause") for one in choice.reasons if one.code == "shot.refused"]
    assert "pixels_short" in causes
    assert choice.reasons[-1].code == "shot.chosen"


def test_an_enlarged_shot_states_the_factor_it_needs() -> None:
    """ADR-0116 §2: up to the upscaler's x4 is allowed, and the choice states the factor."""
    small = picture(size=(520, 325))
    shot = offer(small, "close")
    assert shot is not None
    holds, upscale = shot.holds((400, 250), ShotRules(), density=2.0)
    assert holds and upscale > 1.0


def test_the_keep_share_is_a_row_and_a_stricter_one_refuses_a_looser_shot() -> None:
    """A band is a strip through the figure: legal only when the host states the share it keeps."""
    one = picture()
    loose = ask(one, Ask(aspect=16 / 9, prefer=("band",), min_keep=0.2))
    strict = ask(one, Ask(aspect=16 / 9, prefer=("band",)))
    assert loose.shot.name == "band"
    assert strict.shot.name == "wide"
    assert strict.reasons[0].params["cause"] == "subject_cut"


def test_a_picture_that_states_nothing_offers_the_whole_frame() -> None:
    bare = picture(subject=None, focus=None)
    assert names(bare) == ["wide"]
    choice = ask(bare, Ask(aspect=3 / 2, fill=True, px=(300, 200)))
    assert choice.shot.name == "wide"
    assert choice.kept == 1.0


def test_the_default_preference_is_the_picture_s_own_framing_before_its_width() -> None:
    assert PREFER == ("medium", "close", "band", "wide")


def test_the_crop_rules_carry_the_shot_rows_so_only_one_row_object_travels() -> None:
    rules = PictureCropRules(shots=ShotRules(eye_line=0.25))
    assert rules.shots.eye_line == 0.25
    assert rules.model_dump()["shots"]["keep_share"] == 0.99


def test_the_exhibit_row_states_the_owner_s_three_clauses() -> None:
    rows = ExhibitRules()
    assert rows.lead_wins and rows.lettered_cannot_lead
    assert rows.gallery_share == 0.75
    assert rows.note is not None and "D211" in rows.note


def test_a_shot_s_box_is_inside_the_picture_s_frame() -> None:
    for shot in offers(picture(subject=[0.02, 0.02, 0.30, 0.30])):
        x0, y0, x1, y1 = shot.box
        assert 0.0 <= x0 < x1 <= 1.0
        assert 0.0 <= y0 < y1 <= 1.0


def test_a_kept_share_is_the_area_the_window_keeps() -> None:
    assert kept_share((0.0, 0.0, 1.0, 1.0), (0.0, 0.0, 0.5, 1.0)) == 0.5
    assert kept_share((0.0, 0.0, 1.0, 1.0), (2.0, 2.0, 3.0, 3.0)) == 0.0
