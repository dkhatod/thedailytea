"""News prints the source's display name from facts, never a feed id."""

from __future__ import annotations

from app.curated.contracts.facts import source_display_name
from app.curated.flow.item_lengths import item_words
from app.curated.styles import load_style
from tests.curated_editor_fixtures import facts

STYLE = load_style()


def test_a_feed_id_is_replaced_by_the_facts_display_name() -> None:
    item = facts("i1").model_copy(
        update={
            "outlet": "hnrss",
            "source_name": "Hacker News: Front Page",
            "source_name_kind": "stated",
        }
    )
    values = item_words(STYLE, item)
    assert values["item.source"] == "Hacker News: Front Page"
    assert values["item.outlet"] == source_display_name(item)
    assert "hnrss" not in str(values)


def test_a_repo_breadcrumb_is_not_a_deck() -> None:
    from app.curated.contracts.blocks import BodyBlock
    from app.curated.facts.body_summary import deck_with_edits
    from tests.curated_picture_fixtures import stated_picture

    body = [
        BodyBlock(kind="image", picture=stated_picture(url="https://example.com/a.jpg")),
        BodyBlock(kind="list", items=["ShinMegamiBoson", "lookatmyquant"]),
        BodyBlock(kind="heading", text="About", level=2),
        BodyBlock(kind="paragraph", text="LookAtMyQuant is a quantization compiler."),
    ]
    text, edits = deck_with_edits("ShinMegamiBoson lookatmyquant", body)
    assert text is None
    assert edits and edits[0][0] == "chrome"


def test_an_editors_two_word_deck_survives_the_same_shape() -> None:
    from app.curated.contracts.blocks import BodyBlock
    from app.curated.facts.body_summary import deck_with_edits

    body = [BodyBlock(kind="paragraph", text="A different sentence follows.")]
    text, edits = deck_with_edits("Paris Revisited", body)
    assert text == "Paris Revisited"
    assert edits == ()


def test_an_episode_credits_the_studio_the_source_states_not_its_own_show() -> None:
    """An AniList episode names the show in the creator slot because the source names no
    person maker; printing it beside the title says the show twice and the studio never.

    The record does state the work's own studio (`ItemFacts.studio`, S1 1 Dec 2026), so that
    is the maker the row prints.
    """
    item = facts(
        "i1",
        kind="episode",
        episode=1,
        series="Black Clover Season 2",
        series_id="anilist:97940",
        creator="Black Clover Season 2",
        outlet="AniList",
    ).model_copy(
        update={"studio": "Studio Pierrot", "source_name": "AniList", "source_name_kind": "label"}
    )
    values = item_words(STYLE, item)
    assert values["item.creator"] == "AniList · Studio Pierrot"
    assert "Black Clover" not in str(values["item.creator"])


def test_a_channel_that_is_also_its_outlet_is_credited_once() -> None:
    """A video's source name and its channel are one name: `Vox · Vox` is not a credit."""
    item = facts("i1", kind="video", creator="Vox", outlet="Vox").model_copy(
        update={"source_name": "Vox", "source_name_kind": "stated"}
    )
    assert item_words(STYLE, item)["item.creator"] == "Vox"
