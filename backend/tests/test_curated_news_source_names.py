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
    from app.curated.contracts.blocks import BodyBlock, Picture
    from app.curated.facts.body_summary import deck_with_edits

    body = [
        BodyBlock(kind="image", picture=Picture(url="https://example.com/a.jpg")),
        BodyBlock(kind="list", items=["ShinMegamiBoson", "lookatmyquant"]),
        BodyBlock(kind="heading", text="About", level=2),
        BodyBlock(kind="paragraph", text="LookAtMyQuant is a quantization compiler."),
    ]
    text, edits = deck_with_edits("ShinMegamiBoson lookatmyquant", body)
    assert text is None
    assert edits and edits[0][0] == "chrome"


def test_an_editors_two_word_deck_survives_the_same_shape() -> None:
    from app.curated.contracts.blocks import BodyBlock, Picture
    from app.curated.facts.body_summary import deck_with_edits

    body = [BodyBlock(kind="paragraph", text="A different sentence follows.")]
    text, edits = deck_with_edits("Paris Revisited", body)
    assert text == "Paris Revisited"
    assert edits == ()
