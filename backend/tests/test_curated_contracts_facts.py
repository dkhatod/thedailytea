"""The facts a real source carries, which the fixture did not force.

Part A was shaped by `material.js`: a picture always had a colour and a label, an
item always had a length, and a date was a sentence. Real items have none of those
guarantees, so these tests state the shape the manager ruled for part B.

Each test fails on the part A models: they are the regression, not a wish list.
"""

from __future__ import annotations

from datetime import UTC, datetime

import pytest
from pydantic import ValidationError

from app.curated.contracts.blocks import Picture
from app.curated.contracts.facts import (
    BodyBlock,
    Creator,
    ItemFacts,
    Length,
    When,
)
from app.curated.contracts.picture_facts import PictureCapacity, facts_for
from tests.curated_picture_fixtures import stated_picture

WHEN = When(at=datetime(2026, 11, 13, 7, 0, tzinfo=UTC), kind="published")


def facts(**overrides: object) -> ItemFacts:
    """One item with the fields every source can state, and nothing else."""
    data: dict[str, object] = {
        "schema_version": "1",
        "item_id": "a1",
        "version_id": "a1@3",
        "source_id": "s1",
        "kind": "article",
        "title": "The ferry adds a 6:10 sailing",
        "creator": Creator(creator_id="c1", name="Harbour Notes"),
        "when": WHEN,
        "language": "en",
        "text_extent": "full",
        "length": Length(value=3, unit="read", source="counted"),
    }
    data.update(overrides)
    return ItemFacts.model_validate(data)


RETIRED_FLAT_FACTS: dict[str, object] = {
    "aspect": "3:2",
    "px_w": 1200,
    "px_h": 800,
    "colour": "#112233",
    "palette": {
        "night": "#111111",
        "accent": "#222222",
        "ink": "#333333",
        "chroma": 0.2,
    },
    "missing": False,
    "sharpness": 0.5,
    "focus_x": 0.5,
    "focus_y": 0.5,
    "contrast": 0.5,
    "ink": 0.1,
    "flat": 0.1,
    "edge": 0.1,
    "shape": {
        "band": "landscape",
        "whole": False,
        "stated": True,
        "aspect": 1.5,
        "unmeasured": True,
    },
}


@pytest.mark.parametrize(("key", "value"), RETIRED_FLAT_FACTS.items())
def test_a_picture_refuses_a_flat_fact_beside_its_facts_record(key: str, value: object) -> None:
    """The retired flat keys are no longer accepted at the Picture boundary."""
    with pytest.raises(ValidationError):
        Picture.model_validate(
            {"url": "https://example.test/p.jpg", "kind": "photograph", key: value}
        )


def test_a_body_image_payload_must_state_its_facts() -> None:
    """A nested body image follows the same one record, not the retired flat keys."""
    with pytest.raises(ValidationError):
        BodyBlock.model_validate(
            {
                "kind": "image",
                "picture": {
                    "url": "https://example.test/p.jpg",
                    "kind": "photograph",
                    "px_w": 1200,
                    "px_h": 800,
                },
            }
        )
    url = "https://example.test/p.jpg"
    block = BodyBlock(
        kind="image",
        picture=Picture(
            url=url,
            kind="photograph",
            facts=facts_for(
                url=url,
                capacity=PictureCapacity(px_w=1200, px_h=800, aspect_label="3:2"),
            ),
        ),
    )
    assert block.picture is not None
    assert block.picture.px_w == 1200


def test_a_picture_copy_does_not_lift_a_flat_fact_into_facts() -> None:
    """A copy updates the picture's own fields; facts change only when facts changes."""
    url = "https://example.test/p.jpg"
    picture = Picture(
        url=url,
        kind="photograph",
        facts=facts_for(
            url=url,
            capacity=PictureCapacity(px_w=1200, px_h=800, aspect_label="3:2"),
        ),
    )
    copied = picture.model_copy(update={"px_w": 3000})
    assert copied.facts == picture.facts
    assert copied.model_dump() == picture.model_dump()


def test_a_picture_states_its_measurement_in_its_facts_record() -> None:
    url = "https://example.test/p.jpg"
    picture = Picture(
        url=url,
        kind="photograph",
        facts=facts_for(
            url=url,
            capacity=PictureCapacity(px_w=1200, px_h=800, aspect_label="3:2"),
        ),
    )
    assert picture.px_w == 1200
    assert picture.px_h == 800
    assert picture.aspect == "3:2"


def test_a_picture_without_a_colour_or_a_label_is_a_fact() -> None:
    """The colour and the label are placeholder fields; a real URL is not."""
    picture = stated_picture(
        kind="photograph",
        url="https://example.test/p.jpg",
        capacity=PictureCapacity(aspect_label="3:2"),
    )
    assert picture.colour is None
    assert picture.label is None
    assert picture.url == "https://example.test/p.jpg"


def test_a_length_states_whether_it_was_stated_or_counted() -> None:
    """A video states its length; an article's is counted from the body (design §5.2)."""
    assert Length(value=31, unit="watch", source="stated").source == "stated"
    with pytest.raises(ValidationError):
        Length(value=3, unit="read")  # type: ignore[call-arg]


def test_an_item_may_have_no_length() -> None:
    """The owner ruled it prints without one, so the fact is optional."""
    assert facts(length=None).length is None


def test_a_date_is_an_instant_and_what_it_means() -> None:
    """`given` was the fixture's words. A fact is a moment and a kind of moment."""
    assert WHEN.kind == "published"
    with pytest.raises(ValidationError):
        When(at=datetime(2026, 11, 13, 7, 0))  # type: ignore[call-arg]
    with pytest.raises(ValidationError, match="timezone"):
        When(at=datetime(2026, 11, 13, 7, 0), kind="published")


def test_a_fact_records_its_version_and_its_series_id() -> None:
    """A fact is built from one immutable item version; a favourite names a series id."""
    episode = facts(
        kind="episode",
        series="Lantern Season",
        series_id="se1",
        episode=8,
        of=12,
        length=Length(value=24, unit="watch", source="stated"),
    )
    assert episode.version_id == "a1@3"
    assert episode.series_id == "se1"


def test_an_episode_needs_its_series_id_as_well_as_its_name() -> None:
    """Continuity reasons and favourites point at ids, so the name alone is not enough."""
    with pytest.raises(ValidationError, match="series_id"):
        facts(kind="episode", series="Lantern Season", episode=8, of=12)


# --- the facts a real pour needed (DK0368 report) ---------------------------


def test_a_real_crop_is_a_fact() -> None:
    """1200x628 reduces to 300:157, which the part A pattern refused."""
    picture = stated_picture(kind="photograph", capacity=PictureCapacity(aspect_label="300:157"))
    assert picture.aspect == "300:157"
    assert (
        stated_picture(kind="photograph", capacity=PictureCapacity(aspect_label="1:1")).aspect
        == "1:1"
    )


def test_a_crop_more_precise_than_five_digits_is_not_a_shape() -> None:
    """Five digits a side is generous already: a shape is a ratio, not a measurement."""
    with pytest.raises(ValidationError):
        PictureCapacity(aspect_label="123456:157")
    with pytest.raises(ValidationError):
        PictureCapacity(aspect_label="3:2 landscape")


def test_a_body_image_may_state_no_kind_and_no_size() -> None:
    """A source's own inline image states a URL; 28 of 120 real ones stated no size."""
    picture = stated_picture(url="https://example.test/inline.jpg")
    assert picture.kind is None
    assert picture.aspect is None
    block = BodyBlock(kind="image", picture=picture)
    assert block.picture is not None
    assert block.picture.aspect is None


def test_an_item_names_its_outlet_apart_from_its_creator() -> None:
    """The paper prints the publication beside the person who wrote it."""
    item = facts(
        creator=Creator(creator_id="c2", name="Eric Bangeman"),
        outlet="ars technica",
    )
    assert item.creator.name == "Eric Bangeman"
    assert item.outlet == "ars technica"
    assert facts().outlet is None


def test_a_block_may_state_how_many_words_it_holds() -> None:
    """A preview is priced by the paragraphs it prints, so the count is a fact."""
    block = BodyBlock(kind="paragraph", text="One short paragraph.", words=3)
    assert block.words == 3
    assert BodyBlock(kind="paragraph", text="One short paragraph.").words is None
    with pytest.raises(ValidationError):
        # A negative count is the invalid value under test, not a typo.
        BodyBlock(
            kind="paragraph",
            text="One short paragraph.",
            words=-1,  # type: ignore[bad-argument-type]
        )


def test_an_item_states_its_language_and_never_assumes_one() -> None:
    """A Japanese title must not take the Latin width table, so English is not a default."""
    assert facts(language="ja").language == "ja"
    data = dict(facts().model_dump())
    del data["language"]
    with pytest.raises(ValidationError, match="language"):
        ItemFacts.model_validate(data)


@pytest.mark.parametrize("extent", ["full", "excerpt", "none"])
def test_an_item_states_how_much_of_its_text_it_holds(extent: str) -> None:
    """RSS often carries a source's excerpt; the editor must not feature it as full."""
    assert facts(text_extent=extent).text_extent == extent


def test_an_item_without_a_text_extent_is_refused() -> None:
    """Absent extent is a claim about the body, so silence cannot stand for it."""
    data = dict(facts().model_dump())
    del data["text_extent"]
    with pytest.raises(ValidationError, match="text_extent"):
        ItemFacts.model_validate(data)
    with pytest.raises(ValidationError):
        facts(text_extent="partial")


def test_an_article_refuses_episode_numbers() -> None:
    """Step 3 derives the episode from the source; a facts document states one only."""
    with pytest.raises(ValidationError, match="only an episode"):
        facts(episode=3)
    with pytest.raises(ValidationError, match="only an episode"):
        facts(of=9)
