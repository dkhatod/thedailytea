"""One accent resolver for every scope: the article's colour, from the art that votes. ADR-0113
§2. The pictures are the eye study's real leads (the same files the prototype measured), so the test
states the rule on bytes the owner has looked at.
"""

from __future__ import annotations

from app.core.picture_quality import measure
from app.curated.contracts.blocks import Picture
from app.curated.contracts.picture_facts import PictureCapacity, PicturePalette
from app.curated.contracts.picture_tones import _contrast_hex
from app.curated.flow.accent import accent_of, accent_parameters, is_story, named_colour
from app.curated.styles import load_style
from tests.curated_picture_fixtures import stated_picture
from tests.private_study import bytes_of

MERCEDES = "a5e46f9c253b.jpg"  # a car interior under a wide low-chroma sky
VERGE = "1cf10eb0cea4.jpg"  # the Verge's acid-yellow illustration
PAPER = "#f6f2e9"


#: The resolver's taste numbers, read from the style the way `book.py` reads them.
STYLE = load_style()
PARAMETERS = accent_parameters(STYLE)
P = PARAMETERS


def picture_of(name: str, kind: str | None = "photograph") -> Picture:
    """A `Picture` carrying the palette the real desk measured from the file's bytes."""
    quality = measure(bytes_of(name))
    assert quality is not None
    return stated_picture(
        url=f"https://example.test/{name}",
        kind=kind,  # type: ignore[arg-type]
        capacity=PictureCapacity(px_w=quality.px_w, px_h=quality.px_h),
        palette=PicturePalette.model_validate(quality.palette),
    )


def test_a_measured_photograph_votes_and_a_marked_picture_does_not() -> None:
    """A story photograph votes; a stated illustration or a measured logotype stays silent."""
    assert is_story(picture_of(VERGE)) is True
    assert is_story(picture_of(VERGE, kind="illustration")) is False
    assert is_story(picture_of(VERGE, kind="avatar_or_logo")) is False
    assert is_story(picture_of(VERGE, kind="title_card")) is False


def test_the_words_name_the_colour_that_wins() -> None:
    """The author already told the reader where to look: a named colour beats the strongest."""
    accent = accent_of([picture_of(VERGE)], "the green light on the wheel", "article", parameters=P)
    assert accent.reason.code == "accent.named_by_text"
    assert accent.reason.params["word"] == "green"
    assert accent.reason.params["scope"] == "article"
    assert accent.source_hex is not None
    assert _contrast_hex(accent.deep, PAPER) >= 4.5


def test_a_named_colour_the_picture_does_not_hold_falls_to_the_swatch() -> None:
    """A word the art cannot hold is not an accent: the strongest swatch answers instead."""
    accent = accent_of([picture_of(VERGE)], "a blue queue and a red sign", "article", parameters=P)
    assert accent.reason.code == "accent.from_picture"
    assert "word" not in accent.reason.params
    assert float(accent.reason.params["chroma"]) > 0.2


def test_no_chromatic_winner_prints_ink() -> None:
    """The Mercedes lead is a sky and a grey cabin: no picture votes, so the accent is ink."""
    accent = accent_of(
        [picture_of(MERCEDES)], "the green of the hands-free icon", "article", parameters=PARAMETERS
    )
    assert accent.reason.code == "accent.ink"
    assert accent.vivid == accent.deep
    assert accent.source_hex is None


def test_an_illustration_cannot_colour_an_article() -> None:
    """The publisher's own drawing is not the story's colour, however loud it is."""
    accent = accent_of([picture_of(VERGE, kind="illustration")], "green", "article", parameters=P)
    assert accent.reason.code == "accent.ink"


def test_every_scope_states_itself_in_the_reason() -> None:
    """One resolver, four scopes: the reason names the scope and the item it speaks for."""
    for scope in ("article", "show", "channel", "day"):
        accent = accent_of([picture_of(VERGE)], "", scope, item="item-7", parameters=PARAMETERS)
        assert accent.reason.kind == "accent"
        assert accent.reason.params["scope"] == scope
        assert accent.reason.params["item"] == "item-7"


def test_the_first_colour_named_is_the_one_meant() -> None:
    """Reading order, not lexicon order: the piece states one accent and it is the first."""
    assert named_colour("the red queue behind a green light") == ("red", 29.0)
    assert named_colour("a green light and a red queue") == ("green", 145.0)
    assert named_colour("a canceled trip") == ("red", 29.0)
    assert named_colour("no colour at all") is None


def test_a_named_colour_the_story_holds_below_the_voting_floor_is_found() -> None:
    """The Mercedes case: the words say green; the icon is a small cluster, not a swatch.

    NR1d 3 (ADR-0113 §2): when the article names a colour, its story pictures are searched
    for that hue at the prototype's lower floor (0.006), before the plain swatch answers.
    """
    from app.curated.contracts.picture_facts import PaletteCluster

    picture = picture_of(MERCEDES)
    palette = picture.facts.palette
    assert palette is not None
    green = PaletteCluster(hex="#0cc579", share=0.008, L=0.72, C=0.16, H=150.0)
    facts = picture.facts.model_copy(
        update={
            "palette": palette.model_copy(
                update={
                    "vivid": None,
                    "vivid_hue": None,
                    "clusters": (*palette.clusters, green),
                }
            )
        }
    )
    accent = accent_of(
        [picture.model_copy(update={"facts": facts})],
        "the green of the car's hands-free icon " * 7,
        "article",
        parameters=PARAMETERS,
    )
    assert accent.reason.code == "accent.named_by_text"
    assert accent.reason.params["word"] == "green"
    assert accent.reason.params["source"] == "text"
    assert accent.source_hex == "#0cc579"
    assert _contrast_hex(accent.deep, PAPER) >= 4.5


def test_a_word_no_picture_holds_still_falls_to_the_picture_s_swatch() -> None:
    """A named colour the story does not hold is not an accent: the strongest swatch answers."""
    picture = picture_of(VERGE)
    accent = accent_of([picture], "a violet sky", "article", parameters=PARAMETERS)
    assert accent.reason.code == "accent.from_picture"
