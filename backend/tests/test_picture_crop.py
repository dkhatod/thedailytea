"""The crop law: a plate shows what the picture is OF, or says it could not (BRIEF-SC1).

The falsifier is 26 real pictures of the four nights (`evidence/crops/sc1/cases.py`); the rows below
are the ones that lost by eye with the law at base 4eb60090, written here as the same facts the
night's measured overlay states (pixels, subject box, burned-in lettering). Each test is a way the
rule could be wrong:

- a title card, a tweet screenshot, an org chart or a logotype must not have its words cut, and when
  no crop of the aspect keeps them the picture FITS WHOLE instead of being cut;
- a figure (a product, key art, a person) is kept whole when the box allows it, and a figure that is
  taller than the box is a best-effort crop, never a letterbox;
- the trust gates are facts, measured on the falsifier: a mark by its kind, a speck, a subject
  that is made of words, and no subject at all. A real two-figure face with a *thin* mask
  (fill 0.214) stays trusted, so the mask's own density is not the gate;
- the thresholds are style data: a row that changes makes the same picture trusted;
- `crop_of` states its basis as a reason code and its fit as its own outcome.
"""

from __future__ import annotations

from typing import TypedDict

import pytest

from app.curated.contracts.picture_crop_rules import PictureCropRules
from app.curated.contracts.picture_facts import of
from app.curated.facts.picture_crop import Crop, crop_of, kept_share, subject_trust
from app.curated.facts.pictures import safe_crop, sized

Box = tuple[float, float, float, float]


class PictureFixture(TypedDict, total=False):
    """The keywords one fixture states to `picture`, each with its own type.

    A plain dict would infer a union of every value and a `**fixture` unpack would lose the
    parameter types; this states the eight rows' facts as the helper reads them.
    """

    url: str
    width: int | None
    height: int | None
    kind: str | None
    label: str | None
    caption: str | None
    subject: Box | None
    figures: tuple[Box, ...]
    count: int | None
    coverage: float
    baked: tuple[Box, ...]
    focus: tuple[float, float] | None


def picture(
    *,
    url: str = "https://example.test/plate.jpg",
    width: int | None = 480,
    height: int | None = 360,
    kind: str | None = None,
    label: str | None = None,
    caption: str | None = None,
    subject: Box | None = None,
    figures: tuple[Box, ...] = (),
    count: int | None = None,
    coverage: float = 0.2,
    baked: tuple[Box, ...] = (),
    focus: tuple[float, float] | None = None,
):
    """One picture stating exactly the facts a night's overlay states."""
    measured = (
        None
        if subject is None
        else {
            "box": list(subject),
            "coverage": coverage,
            "source": "subject.mask.u2netp",
            "figures": [
                {"box": list(one), "coverage": coverage} for one in (figures or (subject,))
            ],
            "count": count if count is not None else len(figures or (subject,)),
        }
    )
    one = sized(
        kind=kind,
        url=url,
        label=label,
        caption=caption,
        width=width,
        height=height,
        focus_x=focus[0] if focus else None,
        focus_y=focus[1] if focus else None,
        subject=measured,
        baked_text=[list(box) for box in baked] or None,
    )
    assert one is not None
    return one


# --- the 26's losing rows, as the facts the nights state ------------------------------------

#: A tweet screenshot, 1024x576: three headline lines matter (>= 2 % of the frame each), and the
#: right-hand diagram is not words. At 4:5 the window is 0.45 of the width and the lines span 0.59.
TWEET: PictureFixture = {
    "width": 1024,
    "height": 576,
    "subject": (0.0, 0.237, 0.95, 0.669),
    "figures": ((0.0, 0.25, 0.681, 0.656), (0.719, 0.237, 0.95, 0.669)),
    "count": 3,
    "coverage": 0.3,
    "baked": (
        (0.049, 0.265, 0.621, 0.36),
        (0.747, 0.269, 0.897, 0.31),
        (0.046, 0.375, 0.595, 0.452),
        (0.049, 0.481, 0.636, 0.567),
        (0.046, 0.903, 0.216, 0.943),
    ),
}

#: A 2011 tweet card, 600x523, seven mattering lines down a full-height column.
TWEET_2011 = {
    "width": 600,
    "height": 523,
    "subject": (0.106, 0.131, 0.969, 0.975),
    "coverage": 0.63,
    "baked": (
        (0.273, 0.164, 0.788, 0.207),
        (0.273, 0.221, 0.811, 0.261),
        (0.272, 0.272, 0.918, 0.312),
        (0.271, 0.322, 0.846, 0.364),
        (0.566, 0.514, 0.919, 0.554),
        (0.128, 0.877, 0.936, 0.912),
    ),
}

#: The gorilla still, 480x360: the burned-in subtitle ("SEARCH FOR / A FRIEND") is two boxes at the
#: foot of the figure. At 4:5 the old law cut it to "RCH FOR / IEND".
GORILLA: PictureFixture = {
    "width": 480,
    "height": 360,
    "subject": (0.062, 0.163, 0.731, 0.831),
    "coverage": 0.22,
    "baked": (
        (0.842, 0.156, 0.977, 0.227),
        (0.067, 0.622, 0.5, 0.704),
        (0.062, 0.721, 0.383, 0.801),
    ),
}

#: A title card, 480x360: the two title lines cover 10.7 % of the frame, so the picture is its
#: words.
TITLE_CARD = {
    "width": 480,
    "height": 360,
    "subject": (0.031, 0.163, 0.963, 0.831),
    "coverage": 0.4,
    "baked": (
        (0.066, 0.641, 0.69, 0.714),
        (0.066, 0.738, 0.915, 0.811),
    ),
}

#: A real two-figure press photo, 480x360, whose mask is thin (fill 0.214): trusted, not diffuse.
PRESS = {
    "width": 480,
    "height": 360,
    "subject": (0.331, 0.15, 0.656, 0.706),
    "figures": ((0.331, 0.15, 0.656, 0.281), (0.4, 0.669, 0.562, 0.706)),
    "count": 2,
    "coverage": 0.047,
    "baked": ((0.398, 0.159, 0.623, 0.202), (0.395, 0.663, 0.611, 0.712)),
}

#: A product shot, 3000x2000: the glasses run to 0.863 of the width, so a 4:5 box of 0.844 cuts the
#: right temple arm unless the crop is placed on the subject.
GLASSES: PictureFixture = {
    "width": 3000,
    "height": 2000,
    "subject": (0.237, 0.25, 0.863, 0.781),
    "coverage": 0.256,
}

#: A full-body portrait, 4480x6720: taller than any 3:2 box, so a 3:2 crop is best effort.
PORTRAIT: PictureFixture = {
    "width": 4480,
    "height": 6720,
    "subject": (0.069, 0.156, 0.881, 0.85),
    "coverage": 0.401,
}

#: AniList key art, 230x326: the figure is kept whole at 4:5 and cut at 3:2 by the old law.
KEY_ART: PictureFixture = {
    "width": 230,
    "height": 326,
    "subject": (0.169, 0.256, 0.619, 0.925),
    "coverage": 0.165,
}

#: A logotype, 312x114: one lettering box 0.55 of the height, taller than a 3:2 box of 0.548.
LOGOTYPE: PictureFixture = {
    "width": 312,
    "height": 114,
    "kind": "avatar_or_logo",
    "url": "https://pwn.ai/upload2shell/assets/pwn-ai-logo.png",
    "subject": (0.106, 0.25, 0.787, 0.706),
    "figures": (
        (0.106, 0.25, 0.269, 0.706),
        (0.331, 0.287, 0.463, 0.5),
        (0.475, 0.287, 0.644, 0.5),
        (0.662, 0.287, 0.787, 0.5),
    ),
    "count": 4,
    "coverage": 0.067,
    "baked": ((0.113, 0.26, 0.812, 0.81),),
    "focus": (0.417, 0.452),
}

#: A game frame, 480x360: the mask grabbed a sign 0.6 % of the frame (a speck), and a 0.2 % mark.
SPECK: PictureFixture = {
    "width": 480,
    "height": 360,
    "subject": (0.119, 0.3, 0.181, 0.394),
    "coverage": 0.004,
    "baked": ((0.065, 0.188, 0.143, 0.269),),
}

#: A word wall, 1024x536, stating no subject.
WORD_WALL: PictureFixture = {
    "width": 1024,
    "height": 536,
    "url": "https://blog.archive.org/wp-content/uploads/2026/11/Salon-Logos-Background-2.png",
    "subject": None,
    "baked": (
        (0.0, 0.05, 0.4, 0.22),
        (0.45, 0.1, 0.95, 0.3),
        (0.02, 0.35, 0.5, 0.55),
        (0.5, 0.45, 0.99, 0.68),
        (0.0, 0.7, 0.48, 0.9),
        (0.52, 0.72, 0.98, 0.95),
    ),
}


def test_a_tweet_screenshot_keeps_its_headline_at_3_2() -> None:
    """The headline lines are words: three lines span 0.59 of a 1024 frame, and a 3:2 window holds
    0.84 of the width, so the crop slides to the left edge and keeps every one of them. The small
    `1h` mark (0.9 % of the frame) is furniture and may fall outside."""
    crop = crop_of(picture(**TWEET), 3 / 2)
    for box in (TWEET["baked"][0], TWEET["baked"][2], TWEET["baked"][3]):
        assert kept_share(box, crop.box) == 1.0, f"the crop cuts the line at {box}"
    assert crop.reason.params["words"] == 3
    assert crop.reason.params["words_kept"] == 1.0


def test_a_tweet_screenshot_fits_whole_at_4_5() -> None:
    """A 4:5 window holds 0.45 of a 16:9 frame's width and the lines span 0.59: nothing keeps them,
    so the picture fits whole on the paper rather than showing half a headline."""
    crop = crop_of(picture(**TWEET), 4 / 5)
    assert crop.fit == "whole"
    assert crop.box == (0.0, 0.0, 1.0, 1.0)
    assert crop.reason.code == "crop.fit_whole"


def test_a_2011_tweet_card_keeps_its_lines_at_3_2() -> None:
    crop = crop_of(picture(**TWEET_2011), 3 / 2)
    for box in TWEET_2011["baked"]:
        assert kept_share(box, crop.box) == 1.0, f"the crop cuts the line at {box}"


def test_a_gorilla_still_keeps_its_burned_in_caption_at_4_5() -> None:
    """`SEARCH FOR A FRIEND` is 5.4 % of the frame: the subject cannot be kept whole at 4:5, but the
    words must be, and the old law cut them to `RCH FOR IEND`."""
    crop = crop_of(picture(**GORILLA), 4 / 5)
    assert kept_share(GORILLA["baked"][1], crop.box) == 1.0
    assert kept_share(GORILLA["baked"][2], crop.box) == 1.0


def test_a_product_shot_is_centred_on_the_product_at_4_5() -> None:
    """The glasses span 0.626 of a 3:2 frame's width and a 4:5 window holds 0.533: the product
    cannot be kept whole at this aspect (the plate should ask for a `wide` shot, ADR-0116), so the
    law does the most it can and states the share it kept."""
    crop = crop_of(picture(**GLASSES), 4 / 5)
    subject = GLASSES["subject"]
    assert subject is not None, "the product shot states its subject"
    window = (4 / 5) / (3000 / 2000)
    best = round(window / (subject[2] - subject[0]), 4)
    assert kept_share(subject, crop.box) == best
    assert crop.reason.params["kept"] == best
    assert crop.fit == "cover"


def test_a_product_shot_is_whole_at_its_own_aspect() -> None:
    crop = crop_of(picture(**GLASSES), 3 / 2)
    subject = GLASSES["subject"]
    assert subject is not None, "the product shot states its subject"
    assert crop.box == (0.0, 0.0, 1.0, 1.0)
    assert kept_share(subject, crop.box) == 1.0


def test_a_key_art_figure_is_kept_whole_at_4_5() -> None:
    crop = crop_of(picture(**KEY_ART), 4 / 5)
    subject = KEY_ART["subject"]
    assert subject is not None, "the key art states its figure"
    assert kept_share(subject, crop.box) == 1.0
    assert crop.reason.code == "crop.subject"


def test_a_full_body_portrait_is_a_best_effort_crop_not_a_letterbox() -> None:
    """A figure taller than the box is cut at the knees, as a magazine cuts it: the crop says how
    much it kept, and it never letterboxes a figure that simply does not fit."""
    crop = crop_of(picture(**PORTRAIT), 3 / 2)
    assert crop.fit == "cover"
    assert crop.reason.code == "crop.subject"
    assert 0.0 < float(crop.reason.params["kept"]) < 1.0


def test_a_title_card_is_untrusted_by_its_words() -> None:
    """The two title lines cover 10.7 % of the frame: the picture is its words."""
    trust = subject_trust(picture(**TITLE_CARD))
    assert trust.trusted is False
    assert trust.why == "words"


def test_a_title_card_fits_whole_when_the_title_cannot_be_kept() -> None:
    """At 4:5 a 4:3 frame's window holds 0.6 of the width and the long title line spans 0.85."""
    crop = crop_of(picture(**TITLE_CARD), 4 / 5)
    assert crop.fit == "whole"
    assert crop.reason.code == "crop.fit_whole"


def test_a_logotype_is_untrusted_by_its_kind_and_fits_whole() -> None:
    trust = subject_trust(picture(**LOGOTYPE))
    assert trust.trusted is False
    assert trust.why == "kind"
    crop = crop_of(picture(**LOGOTYPE), 3 / 2)
    assert crop.fit == "whole"


def test_a_speck_is_untrusted_and_does_not_drag_the_crop() -> None:
    """A 0.6 % sign is not the picture's subject, and its 0.2 % mark is furniture: the crop centres
    on the frame instead of chasing either."""
    trust = subject_trust(picture(**SPECK))
    assert trust.trusted is False
    assert trust.why == "speck"
    crop = crop_of(picture(**SPECK), 3 / 2)
    assert crop.fit == "cover"
    assert crop.reason.code == "crop.subject_untrusted"
    assert abs((crop.box[0] + crop.box[2]) / 2 - 0.5) < 0.02


def test_a_picture_that_states_no_subject_is_untrusted() -> None:
    """No subject is not a subject: the crop keeps the words and the centre of detail."""
    wall: PictureFixture = {**WORD_WALL, "url": "https://example.test/wall.png"}
    trust = subject_trust(picture(**wall))
    assert trust.trusted is False
    assert trust.why == "no_subject"


def test_a_word_wall_named_by_its_address_is_untrusted_by_its_kind() -> None:
    """The real row's address says `Salon-Logos-…`, so the mark rule reads it first and says why."""
    trust = subject_trust(picture(**WORD_WALL))
    assert trust.trusted is False
    assert trust.why == "kind"


def test_a_word_wall_fits_whole_because_no_crop_keeps_its_words() -> None:
    crop = crop_of(picture(**WORD_WALL), 3 / 2)
    assert crop.fit == "whole"
    assert crop.reason.code == "crop.fit_whole"


def test_a_real_two_figure_face_stays_trusted_at_a_thin_mask() -> None:
    """Positive control: this face measures a mask fill of 0.214, below the 5th percentile of the
    corpus, and it is a face. The gate is the words, not the mask's density."""
    trust = subject_trust(picture(**PRESS))
    assert trust.trusted is True
    assert trust.why is None
    crop = crop_of(picture(**PRESS), 3 / 2)
    assert kept_share(PRESS["subject"], crop.box) == 1.0


def test_the_lettering_floor_is_two_percent_of_the_frame() -> None:
    """A 1 % stamp in the corner is furniture: it does not move a crop that keeps the subject."""
    stamp = (0.0, 0.0, 0.1, 0.1)
    plain = crop_of(picture(**GLASSES), 4 / 5)
    glasses: PictureFixture = {**GLASSES, "baked": (stamp,)}
    stamped = crop_of(picture(**glasses), 4 / 5)
    assert stamped.box == plain.box
    assert stamped.reason.params["words"] == 0
    assert stamped.reason.code == "crop.subject"


def test_the_thresholds_are_a_row_and_not_a_constant() -> None:
    """A row that says lettering matters only above half the frame makes the title card trusted."""
    rules = PictureCropRules(words_share=0.5, word_min_share=0.02, speck_share=0.04)
    assert subject_trust(picture(**TITLE_CARD), rules).trusted is True
    assert subject_trust(picture(**TITLE_CARD)).trusted is False


def test_the_shipped_row_states_the_measured_thresholds() -> None:
    rules = PictureCropRules()
    assert rules.words_share == 0.10
    assert rules.word_min_share == 0.02
    assert rules.speck_share == 0.04
    assert rules.note, "a style row states why its numbers are what they are"


def test_crop_of_states_its_basis_and_the_share_it_kept() -> None:
    crop = crop_of(picture(**GLASSES), 3 / 2)
    assert isinstance(crop, Crop)
    assert crop.reason.kind == "facts"
    assert crop.reason.code == "crop.subject"
    assert crop.reason.params["aspect"] == 1.5
    assert crop.reason.params["kept"] == 1.0
    assert crop.fit == "cover"


def test_an_untrusted_crop_states_why_it_could_not_trust_the_subject() -> None:
    crop = crop_of(picture(**SPECK), 3 / 2)
    assert crop.reason.code == "crop.subject_untrusted"
    assert crop.reason.params["why"] == "speck"


@pytest.mark.parametrize("aspect", [1.0, 3 / 2, 4 / 5, 16 / 9, 2 / 3])
def test_a_crop_never_leaves_the_frame(aspect: float) -> None:
    for facts in (TWEET, GORILLA, GLASSES, PORTRAIT, KEY_ART, LOGOTYPE, SPECK, WORD_WALL):
        box = crop_of(picture(**facts), aspect).box
        assert 0.0 <= box[0] < box[2] <= 1.0
        assert 0.0 <= box[1] < box[3] <= 1.0


@pytest.mark.parametrize("aspect", [3 / 2, 4 / 5, 16 / 9])
def test_safe_crop_is_the_box_crop_of_states(aspect: float) -> None:
    """`safe_crop` keeps its signature and its answer: every caller that draws a box reads it."""
    for facts in (TWEET, GORILLA, GLASSES, PORTRAIT, KEY_ART, LOGOTYPE, SPECK, WORD_WALL):
        one = picture(**facts)
        assert safe_crop(one, aspect) == crop_of(one, aspect).box


def test_a_picture_with_no_facts_is_cropped_about_its_centre() -> None:
    """Nothing here invents a subject: no pixels, no subject, no words is a centred crop."""
    one = picture(width=None, height=None, subject=None)
    assert of(one).capacity.subject is None
    x0, y0, x1, y1 = safe_crop(one, 3 / 2)
    assert x0 == 0.0 and x1 == 1.0
    assert abs((y0 + y1) / 2 - 0.5) < 1e-9
