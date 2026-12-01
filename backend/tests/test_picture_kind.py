"""Picture KIND: three kinds measured from facts the engine holds, and a `None` that is honest.

The owner's rule (design §13, 30 November 2026): every item carries its best picture, "measured,
with its kind known (photograph, title card, avatar or logo, screenshot, video still)", so the
opener rows can refuse an avatar as a lead and a title card never prints beside its own head.
No kind here is guessed: each one names a fact the engine measured (`animated` from the file's
frame count, `avatar_or_logo` from the source's own name for the file, `title_card` from the card
rule calibrated on lettering over a flat ground). `photograph` is never inferred from the absence
of marks; a picture the facts cannot name states `None`.
"""

from __future__ import annotations

import io
import json
from pathlib import Path
from typing import get_args

import pytest

from app.core.picture_quality import measure
from app.curated.contracts.blocks import PictureKind
from app.curated.contracts.picture_facts import (
    AUTHOR_IMAGE,
    AVATAR_OR_LOGO_LABELS,
    FURNITURE_LABELS,
    PictureCapacity,
    address_refusal,
    is_avatar_or_logo,
)
from app.curated.facts.pictures import kind_of, lead_picture, sized

#: The real GitHub avatar EVIDENCE-6 F2 named as day-28's lead picture.
GITHUB_AVATAR = "https://avatars.githubusercontent.com/u/348410951?s=60&v=4"

#: The real writer's headshot family that leads 55 Verge items.
VERGE_HEADSHOT = (
    "https://platform.theverge.com/wp-content/uploads/sites/2/chorus/"
    "author_profile_images/1958/19580813_10100309661411955_603967837_o.jpg"
)

#: A measured photograph: the Verge Tesla frame the census re-measured (2040 x 1360).
PHOTOGRAPH = PictureCapacity(
    px_w=2040, px_h=1360, sharpness=0.886, contrast=0.528, ink=0.663, flat=0.092, edge=0.188
)

#: A title card: lettering on a flat ground, the numbers the card rule was calibrated on.
TITLE_CARD = PictureCapacity(
    px_w=1280, px_h=720, sharpness=0.52, contrast=0.833, ink=0.12, flat=0.70, edge=0.20
)


#: The private corpus, when this clone has it; a corpus test skips without it.
CORPUS = Path(__file__).resolve().parents[2] / "harness-local" / "corpus" / "real"


def test_a_github_avatar_is_named_not_guessed() -> None:
    picture = lead_picture({"image": {"url": GITHUB_AVATAR, "width": 60, "height": 60}})
    assert picture is not None
    assert picture.kind == "avatar_or_logo"


def test_a_writers_headshot_is_an_identity_not_a_photograph() -> None:
    assert is_avatar_or_logo(VERGE_HEADSHOT)
    assert address_refusal(VERGE_HEADSHOT) == "author_image"
    picture = lead_picture({"image": {"url": VERGE_HEADSHOT, "width": 600, "height": 600}})
    assert picture is not None
    assert picture.kind == "avatar_or_logo"


def test_a_title_card_is_the_card_measure_the_style_already_owns() -> None:
    assert kind_of(url="https://i.ytimg.com/vi/x/maxresdefault.jpg", capacity=TITLE_CARD) == (
        "title_card"
    )


def test_a_photograph_states_no_kind_rather_than_guessing() -> None:
    assert kind_of(url="https://example.com/photo.jpg", capacity=PHOTOGRAPH) is None
    picture = sized(
        url="https://example.com/photo.jpg",
        picture_facts={
            "capacity": PHOTOGRAPH.model_dump(mode="json"),
            "affordance": {"usable_work_art": True, "refusal": None, "measured": True},
        },
    )
    assert picture is not None
    assert picture.kind is None


def test_an_animation_is_measured_from_the_files_own_frames() -> None:
    from PIL import Image

    frame = Image.new("RGB", (32, 32), (200, 30, 30))
    second = Image.new("RGB", (32, 32), (30, 30, 200))
    moving = io.BytesIO()
    frame.save(moving, format="GIF", save_all=True, append_images=[second], duration=100)
    still = io.BytesIO()
    frame.save(still, format="GIF")
    moving_quality = measure(moving.getvalue())
    still_quality = measure(still.getvalue())
    assert moving_quality is not None and moving_quality.animated is True
    assert still_quality is not None and still_quality.animated is False
    capacity = PictureCapacity(px_w=32, px_h=32, animated=True)
    assert kind_of(url="https://example.com/x.gif", capacity=capacity) == "animated"


def test_an_unmeasured_animation_state_is_not_a_still() -> None:
    """`None` is "not measured", never `False`: an older payload states no answer."""
    assert PictureCapacity(px_w=500, px_h=500).animated is None
    assert kind_of(url="https://example.com/x.jpg", capacity=PictureCapacity()) is None


def test_a_stated_kind_is_never_overwritten() -> None:
    """A derivation never overwrites a fact: the video adapter states its own still."""
    picture = sized(kind="video still", url=GITHUB_AVATAR, width=60, height=60)
    assert picture is not None
    assert picture.kind == "video still"


def test_the_avatar_labels_are_one_narrow_reading_of_the_chrome_labels() -> None:
    assert set(AVATAR_OR_LOGO_LABELS) <= set(FURNITURE_LABELS)
    assert is_avatar_or_logo("https://www.gravatar.com/avatar/abc") is True
    assert is_avatar_or_logo("https://cdn.example.com/photo-of-a-dog.jpg") is False
    assert is_avatar_or_logo(None) is False


def test_the_route_vocabulary_names_the_kind_and_its_animation() -> None:
    """The opener's style rows read the kind as a data path, never a second rule language."""
    from app.curated.contracts.form_route import FACT_PATHS, PICTURE_PATHS

    assert "facts.picture.kind" in PICTURE_PATHS
    assert "facts.picture.kind" in FACT_PATHS
    assert "facts.picture.facts.capacity.animated" in FACT_PATHS
    assert set(get_args(PictureKind)) >= {"avatar_or_logo", "title_card", "animated"}


@pytest.mark.skipif(
    not CORPUS.is_dir(),
    reason="the private corpus is not in this clone",
)
def test_the_corpus_avatars_are_named_and_a_real_photograph_is_not() -> None:
    """A positive control and its falsifier on real days (checklist 12a3)."""
    avatars = photographs = 0
    for path in sorted(CORPUS.glob("*.json")):
        for item in json.loads(path.read_text()).get("items") or []:
            picture = lead_picture(item.get("payload") or {})
            if picture is None:
                continue
            avatars += 1 if picture.kind == "avatar_or_logo" else 0
            photographs += 1 if picture.kind is None else 0
    assert avatars >= 20, "the GitHub avatar and author-headshot families must be named"
    assert photographs > avatars, "most pictures are not identities: the rule must not swallow them"
    assert AUTHOR_IMAGE.pattern  # the one address rule both readers share
