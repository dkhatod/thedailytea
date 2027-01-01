"""The poster rung's facts: baked lettering, the quiet region's ground, the stated credit label.

Each fact is a measured answer with a falsifier. One image states the fact; a control image that
must not state it sits beside it, because a detector that fires on everything is not a measure.
"""

from __future__ import annotations

import random
from io import BytesIO
from typing import cast

import pytest
from PIL import Image, ImageDraw, ImageFont

from app.core.picture_quality import measure
from app.core.text_detect import available as text_available
from app.curated.facts import StoredVersion, build_facts
from app.curated.facts.adapters import anilist
from app.curated.facts.body_pictures import split_credit
from app.curated.facts.pictures import sized


def png(image: Image.Image) -> bytes:
    buffer = BytesIO()
    image.save(buffer, format="PNG")
    return buffer.getvalue()


def lettered() -> Image.Image:
    """A flat banner with a drawn line of lettering across it: the DARK MACHINE case.

    Set 10 replaced the hand stroke measure with a text detector, so the fixture draws real words:
    a row of filled bars is not lettering, and a detector that read it as lettering would be wrong.
    """
    image = Image.new("RGB", (480, 270), (196, 190, 178))
    draw = ImageDraw.Draw(image)
    draw.text((34, 40), "DARK MACHINE", font=ImageFont.load_default(size=48), fill=(12, 12, 14))
    return image


def smooth() -> Image.Image:
    """A photograph-like ground with no lettering: a gradient, a soft shape and grain.

    The grain is what makes it a photograph and not a synthetic plate: a perfectly flat blob on a
    linear gradient is a shape the detector can read as a region of strokes (measured in set 10 and
    recorded in `docs/picture-facts.md` §7 as a known limitation).
    """
    generator = random.Random(3)  # noqa: S311 - a synthetic frame, not a secret
    image = Image.new("RGB", (480, 270))
    draw = ImageDraw.Draw(image)
    for x in range(480):
        shade = 40 + x * 180 // 480
        draw.line((x, 0, x, 270), fill=(shade, shade, shade))
    draw.ellipse((140, 60, 340, 240), fill=(150, 150, 150))
    pixels = image.load()
    for _ in range(30000):
        x = generator.randrange(480)
        y = generator.randrange(270)
        red, green, blue = pixels[x, y]  # type: ignore[index]
        grain = generator.randint(-25, 25)
        pixels[x, y] = (  # type: ignore[index]
            max(0, min(255, red + grain)),
            max(0, min(255, green + grain)),
            max(0, min(255, blue + grain)),
        )
    return image


@pytest.mark.skipif(not text_available(), reason="the text model or its runtime is not here")
def test_a_drawn_title_states_a_baked_text_box() -> None:
    quality = measure(png(lettered()))
    assert quality is not None
    assert quality.baked_text, "the drawn line of lettering states one box"
    x0, y0, x1, y1 = quality.baked_text[0]
    assert x0 < 0.10 and x1 > 0.65, "the box spans the line of words"
    assert 0.10 < y0 < 0.22 and 0.22 < y1 < 0.35


def test_a_plain_picture_states_no_baked_text() -> None:
    quality = measure(png(smooth()))
    assert quality is not None
    assert quality.baked_text == ()


def test_a_body_picture_carries_the_baked_boxes_it_was_given() -> None:
    picture = sized(
        url="https://cdn.example.test/photos/banner.jpg",
        width=480,
        height=270,
        baked_text=[(0.08, 0.15, 0.9, 0.28)],
    )
    assert picture is not None
    assert picture.facts.capacity.baked_text == ((0.08, 0.15, 0.9, 0.28),)


def test_the_quiet_region_states_its_ground_for_dark_ink() -> None:
    """A light half is the quiet region: dark ink clears the floor there, paper ink does not."""
    image = Image.new("RGB", (512, 512), (240, 240, 240))
    ImageDraw.Draw(image).rectangle((0, 0, 170, 511), fill=(20, 20, 20))
    quality = measure(png(image))
    assert quality is not None
    region = quality.quiet_region
    assert region is not None
    assert cast(float, region["luma"]) > 0.8
    assert cast(float, region["contrast_dark"]) > 10.0
    assert cast(float, region["contrast_light"]) < 1.5


def test_the_quiet_region_of_dark_art_states_the_light_ink() -> None:
    """A dark ground is quiet for paper ink, never for ink: the two ratios say which."""
    image = Image.new("RGB", (512, 512), (18, 42, 34))
    quality = measure(png(image))
    assert quality is not None
    region = quality.quiet_region
    assert region is not None
    assert cast(float, region["luma"]) < 0.35
    assert cast(float, region["contrast_light"]) > 10.0
    assert cast(float, region["contrast_dark"]) < 1.5


def test_a_photo_credit_states_its_medium() -> None:
    caption, credit, label = split_credit("A street at dawn. Photo: Luke Johnson / Getty Images")
    assert caption == "A street at dawn."
    assert credit == "Luke Johnson / Getty Images"
    assert label == "photo"


def test_a_copyright_states_a_right_not_a_medium() -> None:
    _, credit, label = split_credit("A street. \u00a9 2026 Reuters")
    assert credit == "2026 Reuters"
    assert label == "copyright"


def test_an_illustration_credit_states_an_illustration() -> None:
    _, credit, label = split_credit("The map. Illustration: The Verge")
    assert credit == "The Verge"
    assert label == "illustration"


def test_a_caption_with_no_credit_states_no_label() -> None:
    assert split_credit("Protesters gather.") == ("Protesters gather.", None, None)


def anilist_version(**payload: object) -> StoredVersion:
    return StoredVersion(
        item_id="i1",
        version_id="v1",
        source_id="src1",
        plugin_id="anilist",
        type="article",
        title="Fool Night",
        url="https://anilist.co/anime/213457",
        payload={"title": "Fool Night", **payload},
        outlet="AniList",
    )


def test_the_native_title_comes_from_the_payload_the_source_stated() -> None:
    version = anilist_version(
        titles={"english": "Fool Night", "native": "\u30d5\u30fc\u30eb\u30ca\u30a4\u30c8"}
    )
    assert anilist.draft(version).native_title == "\u30d5\u30fc\u30eb\u30ca\u30a4\u30c8"
    assert build_facts(version).native_title == "\u30d5\u30fc\u30eb\u30ca\u30a4\u30c8"


def test_a_source_that_states_no_native_title_states_none() -> None:
    version = anilist_version(titles={"english": "Fool Night"})
    assert build_facts(version).native_title is None


# --- a caption that names its maker as `Name/Outlet` (BRIEF-FX2 §2) ---------------
#
# A page ends a credited figure with the maker and the outlet it prints them for, joined
# by a slash and with no label word ("…vintage Apple stuff. Eric Bangeman/Ars Technica").
# Measured on the Ars home-office essay (1 December 2026): 4 of 7 captioned plates end
# this way and `split_credit` read the credit of none of them (0 of 231 corpus captions).


def test_a_caption_that_names_its_maker_with_a_slash_states_the_credit() -> None:
    figure = "Cycling stuff is starting to overwhelm the vintage Apple stuff."
    caption, credit, label = split_credit(f"{figure} Eric Bangeman/Ars Technica")
    assert caption == figure
    assert credit == "Eric Bangeman/Ars Technica"
    assert label is None, "the page put no word before the name: its medium is unstated"


def test_a_one_word_of_the_page_s_own_can_lead_the_credit() -> None:
    """`Debit card by sdominick/Getty`: the credit is the tail line the page set, "by" and all."""
    assert split_credit("Debit card by sdominick/Getty") == (
        "Debit card",
        "by sdominick/Getty",
        None,
    )


def test_a_slash_that_names_no_maker_is_not_a_credit() -> None:
    """A caption ends where it ends: a slash pair that names no one is the writer's words.

    The falsifier for the rule above — a URL, a stock phrase with `and/or`, a pair of names
    inside a sentence that goes on: none of them states a credit.
    """
    for caption in (
        "The phone ships with iOS and/or Android.",
        "The report is at example.com/politics.",
        "The story the Trump/Vance ticket told in Ohio.",
        "Protesters gather.",
    ):
        assert split_credit(caption) == (caption, None, None)


def test_the_captioned_essay_states_every_credit_it_sets() -> None:
    """The real captions of the essay's day: the four bare tails become credits.

    The captions are the Ars home-office essay's, verbatim from the 1 December night. One
    of them is the plate whose frame shows no dog (`eric-2.jpg`, the Ralph caption).
    """
    captions = {
        "Aurich builds his own office furniture. Aurich Lawson/Ars Technica": (
            "Aurich builds his own office furniture.",
            "Aurich Lawson/Ars Technica",
        ),
        (
            "My office mate is a bull terrier named Ralph who likes to say \u201cwoof\u201d at "
            "passing dogs and pedestrians. Eric Bangeman/Ars Technica"
        ): (
            "My office mate is a bull terrier named Ralph who likes to say \u201cwoof\u201d at "
            "passing dogs and pedestrians.",
            "Eric Bangeman/Ars Technica",
        ),
        (
            "There\u2019s Skyrim memorabilia all over my home, but on my desk you\u2019ll just "
            "find stuff this like Dovakhiin buddy, and my Imperial logo coffee coasters. "
            "Samuel Axon/Ars Technica"
        ): (
            "There\u2019s Skyrim memorabilia all over my home, but on my desk you\u2019ll just "
            "find stuff this like Dovakhiin buddy, and my Imperial logo coffee coasters.",
            "Samuel Axon/Ars Technica",
        ),
        (
            "I tend to make fun of people who have way too many pillows on their beds, but my "
            "gaming couch has the exact same problem at this point. Kyle Orland/Ars Technica"
        ): (
            "I tend to make fun of people who have way too many pillows on their beds, but my "
            "gaming couch has the exact same problem at this point.",
            "Kyle Orland/Ars Technica",
        ),
    }
    for caption, (figure, credit) in captions.items():
        assert split_credit(caption) == (figure, credit, None)
