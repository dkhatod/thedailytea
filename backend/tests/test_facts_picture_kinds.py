"""Picture roles: six kinds for the page, each stated by a fact the engine already holds.

`facts.picture_kinds.role_of` answers the one question a page asks of a picture — is this the
article's own picture, or a made image, a face, an icon, a logotype or a screen? — and names
the fact that decided. These tests pin each rule to a real shape from the nights and to the
falsifier that must not be named otherwise.
"""

from __future__ import annotations

import json
from pathlib import Path
from typing import get_args

import pytest

from app.curated.contracts.blocks import Picture
from app.curated.facts.body import cleaned
from app.curated.facts.body_pictures import essay_pictures
from app.curated.facts.picture_kinds import PictureRole, is_story_picture, role_of
from app.curated.facts.pictures import lead_picture, sized

CORPUS = Path(__file__).resolve().parents[2] / "harness-local" / "corpus" / "nightly"

#: The real writer's headshot family that leads 55 Verge items (test_picture_kind.py, verbatim).
VERGE_HEADSHOT = (
    "https://platform.theverge.com/wp-content/uploads/sites/2/chorus/"
    "author_profile_images/1958/19580813_10100309661411955_603967837_o.jpg"
)

#: A real logotype address, and a real icon address: the source's own name for the file.
LOGO = "https://cdn.example.com/assets/site-logo-2026.png"
ICON = "https://www.google.com/s2/favicons?domain=example.com"

#: The measured photograph the Verge Tesla frame states (test_picture_kind.py).
PHOTO = "https://cdn.example.com/photos/tesla-factory.jpg"

#: The published captions the nights carry, verbatim.
SCREENSHOT_CAPTION = "A screenshot of the top of Amazon\u2019s homepage."
ARs_PLATE = (
    "My office mate is a bull terrier named Ralph who likes to say \u201cwoof\u201d at "
    "passing dogs and pedestrians."
)


def _reason_codes() -> set[str]:
    """Every code `role_of` may state: the closed set the module's docstring table names."""
    return {
        "picture_kind.stated_kind",
        "picture_kind.stated_medium",
        "picture_kind.author",
        "picture_kind.screen",
        "picture_kind.mark",
        "picture_kind.only_candidate",
    }


def test_a_stated_photograph_is_the_story_s_own() -> None:
    picture = sized(kind="photograph", url=PHOTO, width=2040, height=1360)
    assert picture is not None
    role, reason = role_of(picture)
    assert role == "story"
    assert reason.code == "picture_kind.stated_kind"
    assert reason.params == {"kind": "photograph"}
    assert reason.kind == "facts"


def test_a_stated_illustration_is_not_the_story_s_own() -> None:
    for kind in ("illustration", "key art", "sleeve", "title_card"):
        picture = sized(kind=kind, url=PHOTO, width=1200, height=800)
        assert picture is not None
        role, reason = role_of(picture)
        assert role == "illustration", kind
        assert reason.code == "picture_kind.stated_kind"


def test_a_caption_that_states_its_medium_decides_the_role() -> None:
    """`Illustration: …` is the page's own word for a made image; `Photo: …` for a photograph."""
    made = sized(kind=None, url=PHOTO, credit_label="illustration")
    taken = sized(kind=None, url=PHOTO, credit_label="photo")
    assert made is not None and taken is not None
    assert role_of(made)[0] == "illustration"
    assert role_of(made)[1].code == "picture_kind.stated_medium"
    assert role_of(taken)[0] == "story"
    assert role_of(taken)[1].code == "picture_kind.stated_medium"


def test_a_head_shot_is_named_before_any_other_kind() -> None:
    """The writer's own face is an identity, even when the kind measure calls it a logotype."""
    picture = lead_picture({"image": {"url": VERGE_HEADSHOT, "width": 600, "height": 600}})
    assert picture is not None
    assert picture.kind == "avatar_or_logo", "the measured kind still names the identity"
    role, reason = role_of(picture)
    assert role == "head shot"
    assert reason.code == "picture_kind.author"


def test_a_portrait_alt_names_the_writer_s_face() -> None:
    picture = sized(url=PHOTO, label="Photo of Beth Mole")
    assert picture is not None
    assert role_of(picture)[0] == "head shot"


def test_an_identity_mark_is_a_logo_or_an_icon_by_its_address() -> None:
    logo = sized(kind="avatar_or_logo", url=LOGO, width=400, height=120)
    icon = sized(kind="avatar_or_logo", url=ICON, width=32, height=32)
    assert logo is not None and icon is not None
    assert role_of(logo)[0] == "logo"
    assert role_of(icon)[0] == "icon"
    assert role_of(icon)[1].code == "picture_kind.mark"
    assert role_of(icon)[1].params == {"mark": "icon"}


def test_a_url_the_engine_already_reads_as_an_identity_is_a_mark() -> None:
    """`is_avatar_or_logo` is the one address rule; the role reads it rather than a second list."""
    url = "https://avatars.githubusercontent.com/u/348410951?s=60&v=4"
    picture = sized(url=url, width=60, height=60)
    assert picture is not None
    assert role_of(picture)[0] == "icon"


def test_an_alt_that_merely_mentions_a_mark_names_no_role() -> None:
    """The alt names a mark only at its own start, the way `is_furniture_alt` already reads it."""
    said = sized(url=PHOTO, label="Protesters unveil a new logo in the square")
    named = sized(url=PHOTO, label="Logo: Acme, 2026")
    assert said is not None and named is not None
    assert role_of(said)[0] == "story"
    assert role_of(named)[0] == "logo"


def test_a_screenshot_is_stated_by_the_source() -> None:
    stated = sized(kind="screenshot", url=PHOTO, width=1200, height=800)
    captioned = sized(url=PHOTO, cutline=SCREENSHOT_CAPTION)
    assert stated is not None and captioned is not None
    role, reason = role_of(captioned)
    assert role == "screenshot"
    assert reason.code == "picture_kind.screen"
    assert role_of(stated)[0] == "screenshot"


def test_a_picture_no_fact_excludes_is_the_story_s_own_and_says_so() -> None:
    """The measured limit: nothing here measured a photograph, so the reason states that.

    The four real nights state a photograph on the captions of 0, 0, 0 and 5 pictures, so a
    positive-only rule would leave almost every story picture unnamed. The reason names the
    fact it rests on (`picture_kind.only_candidate`), never a claim about pixels.
    """
    picture = sized(url=PHOTO, width=2040, height=1360)
    assert picture is not None
    role, reason = role_of(picture)
    assert role == "story"
    assert reason.code == "picture_kind.only_candidate"
    assert reason.params == {}


def test_is_story_picture_answers_the_one_question_a_style_row_asks() -> None:
    story = sized(kind="photograph", url=PHOTO)
    logo = sized(kind="avatar_or_logo", url=LOGO)
    assert story is not None and logo is not None
    assert is_story_picture(story) is True
    assert is_story_picture(logo) is False


def test_a_body_picture_s_words_are_read_when_the_caller_passes_them() -> None:
    """An in-body picture's caption lives on its block: the caller passes it and the role reads it.

    The 1 December tweet plate is stated as a screenshot in its caption ("Screenshot: X."),
    and the same words reach a lead picture on `picture.caption` and a body picture on
    `BodyPicture.caption`. The fact reads both, and the body picture must not read `story`
    only because the words sit one field away.
    """
    picture = sized(url="https://cdn.example.com/tweet-quoted.png", width=800, height=600)
    assert picture is not None
    words = "Burger King\u2019s 2011 tweet as it appeared. Screenshot: X."
    assert role_of(picture, caption=words)[0] == "screenshot"
    assert role_of(picture, credit_label="illustration")[0] == "illustration"
    assert role_of(picture)[0] == "story"


def test_a_writer_s_captioned_plate_is_the_story_s_own() -> None:
    """The Ars plate whose credit is a bare `Name/Outlet` tail is a story picture."""
    picture = sized(url=PHOTO, cutline=ARs_PLATE, credit="Eric Bangeman/Ars Technica")
    assert picture is not None
    role, reason = role_of(picture)
    assert role == "story"
    assert reason.code == "picture_kind.only_candidate"


def test_the_role_vocabulary_is_the_six_words_the_page_may_print() -> None:
    assert set(get_args(PictureRole)) == {
        "story",
        "illustration",
        "head shot",
        "icon",
        "logo",
        "screenshot",
    }


def test_every_stored_picture_states_one_role_and_one_reason() -> None:
    """The whole corpus, through the fact: no picture is nameless, no reason is unknown."""
    nights = sorted(CORPUS.glob("*.json"))
    if not nights:
        pytest.skip("the private nights are not in this clone")
    codes = _reason_codes()
    seen = 0
    roles: dict[str, int] = {}
    for path in nights:
        doc = json.loads(path.read_text())
        for item in doc.get("items") or []:
            payload = item.get("payload") or {}
            pairs: list[tuple[Picture | None, str | None, str | None]] = [
                (lead_picture(payload), None, None)
            ]
            raw = payload.get("body")
            if isinstance(raw, list):
                pairs.extend(
                    (one.picture, one.caption, one.credit_label)
                    for one in essay_pictures(cleaned(raw).blocks)
                )
            for picture, caption, credit_label in pairs:
                if picture is None:
                    continue
                role, reason = role_of(picture, caption=caption, credit_label=credit_label)
                assert role in get_args(PictureRole)
                assert reason.code in codes, (path.stem, picture.url, reason.code)
                seen += 1
                roles[role] = roles.get(role, 0) + 1
    assert seen > 0
    assert set(roles) <= set(get_args(PictureRole))
    assert roles.get("story", 0) > 0, "the nights hold the article's own pictures"
