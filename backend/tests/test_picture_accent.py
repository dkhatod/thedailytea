"""One accent resolver for every scope: the article's colour, from the art that votes.

ADR-0113 §2. The pictures are the eye study's real leads (the same files the prototype
measured), so the test states the rule on bytes the owner has looked at.
"""

from __future__ import annotations

from pathlib import Path

from app.core.picture_quality import _contrast_hex, measure
from app.curated.contracts.blocks import Picture
from app.curated.flow.accent import accent_of, is_story, named_colour

ASSETS = (
    Path(__file__).resolve().parents[2]
    / "harness-local/agent-workflow/evidence/news-study/study/img"
)
MERCEDES = "a5e46f9c253b.jpg"  # a car interior under a wide low-chroma sky
VERGE = "1cf10eb0cea4.jpg"  # the Verge's acid-yellow illustration
PAPER = "#f6f2e9"


def picture_of(name: str, kind: str | None = "photograph") -> Picture:
    """A `Picture` carrying the palette the real desk measured from the file's bytes."""
    quality = measure((ASSETS / name).read_bytes())
    assert quality is not None
    return Picture.model_validate(
        {
            "url": f"https://example.test/{name}",
            "kind": kind,
            "px_w": quality.px_w,
            "px_h": quality.px_h,
            "palette": quality.palette,
        }
    )


def test_a_measured_photograph_votes_and_a_marked_picture_does_not() -> None:
    """A story photograph votes; a stated illustration or a measured logotype stays silent."""
    assert is_story(picture_of(VERGE)) is True
    assert is_story(picture_of(VERGE, kind="illustration")) is False
    assert is_story(picture_of(VERGE, kind="avatar_or_logo")) is False
    assert is_story(picture_of(VERGE, kind="title_card")) is False


def test_the_words_name_the_colour_that_wins() -> None:
    """The author already told the reader where to look: a named colour beats the strongest."""
    accent = accent_of([picture_of(VERGE)], "the green light on the wheel", "article")
    assert accent.reason.code == "accent.named_by_text"
    assert accent.reason.params["word"] == "green"
    assert accent.reason.params["scope"] == "article"
    assert accent.source_hex is not None
    assert _contrast_hex(accent.deep, PAPER) >= 4.5


def test_a_named_colour_the_picture_does_not_hold_falls_to_the_swatch() -> None:
    """A word the art cannot hold is not an accent: the strongest swatch answers instead."""
    accent = accent_of([picture_of(VERGE)], "a blue queue and a red sign", "article")
    assert accent.reason.code == "accent.from_picture"
    assert "word" not in accent.reason.params
    assert float(accent.reason.params["chroma"]) > 0.2


def test_no_chromatic_winner_prints_ink() -> None:
    """The Mercedes lead is a sky and a grey cabin: no picture votes, so the accent is ink."""
    accent = accent_of([picture_of(MERCEDES)], "the green of the hands-free icon", "article")
    assert accent.reason.code == "accent.ink"
    assert accent.vivid == accent.deep
    assert accent.source_hex is None


def test_an_illustration_cannot_colour_an_article() -> None:
    """The publisher's own drawing is not the story's colour, however loud it is."""
    accent = accent_of([picture_of(VERGE, kind="illustration")], "green", "article")
    assert accent.reason.code == "accent.ink"


def test_every_scope_states_itself_in_the_reason() -> None:
    """One resolver, four scopes: the reason names the scope and the item it speaks for."""
    for scope in ("article", "show", "channel", "day"):
        accent = accent_of([picture_of(VERGE)], "", scope, item="item-7")
        assert accent.reason.kind == "accent"
        assert accent.reason.params["scope"] == scope
        assert accent.reason.params["item"] == "item-7"


def test_the_first_colour_named_is_the_one_meant() -> None:
    """Reading order, not lexicon order: the piece states one accent and it is the first."""
    assert named_colour("the red queue behind a green light") == ("red", 29.0)
    assert named_colour("a green light and a red queue") == ("green", 145.0)
    assert named_colour("a canceled trip") == ("red", 29.0)
    assert named_colour("no colour at all") is None
