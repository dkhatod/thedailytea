"""A plugin with no adapter still prints: the generic adapter, and impossible lengths.

Plan §8.0 "Many kinds of data" (owner, 16 November 2026). Two rules, one test each:

- **Any plugin prints.** An item whose plugin has no adapter is built from the item
  envelope — title, url, time, summary, picture, `length_hint` — so a new kind prints
  as a rundown row or a notice at worst. The builder used to refuse it by name.
- **An impossible length is a fact, not a silence.** A source that states a length
  outside `facts.words`' bounds, or a body whose count does, carries
  `length_issue="implausible"`: the paper states why it prints no minutes instead of
  printing a length nobody can use (DK0393's two real cases: a 2,496-minute PDF and a
  550-minute video).

Every payload here is hand-made and shaped like the envelope `docs/plugins.md` §3
describes, so a red test names one rule rather than one network day.
"""

from __future__ import annotations

from datetime import UTC, datetime

from app.curated.facts import StoredVersion, build_facts
from app.curated.facts.words import MAX_READING_MINUTES, MAX_STATED_MINUTES

AT = datetime(2026, 11, 16, 7, 0, tzinfo=UTC)


def version(
    payload: dict[str, object], *, item_type: str = "article", title: str | None = None
) -> StoredVersion:
    """One stored version of a plugin nobody wrote an adapter for."""
    return StoredVersion(
        item_id="i1",
        version_id="v1",
        source_id="src1",
        plugin_id="a_new_plugin",
        type=item_type,
        payload=payload,
        title=title,
        url="https://market.example/listing/1",
        published_at=AT,
        outlet="Market",
    )


# --- Any plugin prints (the generic adapter) ----------------------------------


def test_an_unknown_plugin_prints_through_the_generic_adapter() -> None:
    """The refusal is gone: the envelope states enough for a row."""
    facts = build_facts(
        version(
            {
                "title": "A walnut desk",
                "summary": "Collect only from the shop door, and bring a van for the legs.",
            }
        )
    )
    assert facts.generic is True
    assert facts.kind == "article"
    assert facts.title == "A walnut desk"
    assert facts.deck == "Collect only from the shop door, and bring a van for the legs."
    assert facts.url == "https://market.example/listing/1"
    assert facts.when is not None and facts.when.at == AT


def test_a_generic_item_has_no_body_and_no_invented_length() -> None:
    """No adapter means no body and no minutes: the paper prints a row, not a story."""
    facts = build_facts(version({"title": "A walnut desk"}))
    assert facts.body == []
    assert facts.text_extent == "none"
    assert facts.length is None


def test_the_envelope_type_names_the_kind_when_it_is_a_known_one() -> None:
    """A kind the contract carries is the kind the row prints as."""
    assert build_facts(version({"title": "A wake"}, item_type="event")).kind == "event"
    assert build_facts(version({"title": "A talk"}, item_type="video")).kind == "video"
    assert build_facts(version({"title": "A plug"}, item_type="podcast")).kind == "podcast"


def test_a_type_the_contract_does_not_carry_is_an_article_with_no_body() -> None:
    """A dropped-in plugin's own type is not guessed at: the row prints as an article."""
    facts = build_facts(version({"title": "A parcel"}, item_type="package_delivery"))
    assert (facts.kind, facts.body) == ("article", [])


def test_a_generic_item_keeps_the_picture_the_payload_states() -> None:
    """The documented convention `image{url,width,height}` is read, as every picture is."""
    facts = build_facts(
        version(
            {
                "title": "A table",
                "image": {"url": "https://img.example/t.jpg", "width": 1200, "height": 800},
            }
        )
    )
    assert facts.picture is not None and facts.picture.url == "https://img.example/t.jpg"
    assert facts.picture.aspect == "3:2"


def test_a_generic_item_states_the_place_the_payload_puts_it() -> None:
    """`place` is the generic convention, and an event states `location`."""
    assert build_facts(version({"title": "A table", "place": "Hackney"})).place == "Hackney"
    event = build_facts(version({"title": "A wake", "location": "Leeds"}, item_type="event"))
    assert event.place == "Leeds"


def test_a_generic_description_stands_in_for_a_missing_summary() -> None:
    """A plugin that states `description` states the same fact as `summary`."""
    facts = build_facts(
        version(
            {
                "title": "A stool",
                "description": (
                    "Oak, 1970s, with its brass fittings, a shallow drawer and a lift-off top."
                ),
            }
        )
    )
    assert facts.deck == "Oak, 1970s, with its brass fittings, a shallow drawer and a lift-off top."


def test_a_generic_length_hint_of_words_counts_reading_minutes() -> None:
    """`length_hint` is the envelope's own length: 476 words is two minutes."""
    facts = build_facts(
        version({"title": "A post", "length_hint": {"kind": "words", "value": 476}})
    )
    assert facts.length is not None
    assert (facts.length.value, facts.length.unit) == (2, "read")


def test_a_generic_length_hint_of_a_duration_states_watching_time() -> None:
    """A duration is seconds, and a video's minutes are watching minutes."""
    video = build_facts(
        version(
            {"title": "A race", "length_hint": {"kind": "duration", "value": 610}},
            item_type="video",
        )
    )
    assert video.length is not None
    assert (video.length.value, video.length.unit) == (11, "watch")
    podcast = build_facts(
        version(
            {"title": "A talk", "length_hint": {"kind": "duration", "value": 610}},
            item_type="podcast",
        )
    )
    assert podcast.length is not None
    assert (podcast.length.value, podcast.length.unit) == (11, "listen")


def test_a_generic_item_is_sanitised_like_the_rest() -> None:
    """The envelope's text is decoded, and its markup never reaches the page."""
    facts = build_facts(
        version(
            {
                "title": "A desk &amp; a chair",
                "summary": "Pick up in Leeds &amp; pay cash on the day you collect the desk.",
            }
        )
    )
    assert facts.title == "A desk & a chair"
    assert facts.deck == "Pick up in Leeds & pay cash on the day you collect the desk."


# --- An impossible length is a fact (DK0393) ----------------------------------


def test_a_counted_length_over_the_bound_is_recorded_as_an_issue() -> None:
    """A body that cannot be read in one sitting of minutes is not a length (2,496 real)."""
    words = MAX_READING_MINUTES * 238 + 1
    facts = build_facts(
        StoredVersion(
            item_id="i3",
            version_id="v3",
            source_id="src2",
            plugin_id="rss",
            type="article",
            payload={
                "title": "Coffeehouses and the Rise of Science [pdf]",
                "author": "Ana Ruiz",
                "body": [{"kind": "paragraph", "text": "word " * words}],
            },
            outlet="Marginalia",
        )
    )
    assert facts.length is None
    assert facts.length_issue == "implausible"


def test_a_stated_length_over_the_bound_is_recorded_as_an_issue() -> None:
    """A 550-minute video states a duration no paper can print (NASA, real)."""
    version_ = StoredVersion(
        item_id="i2",
        version_id="v2",
        source_id="src1",
        plugin_id="youtube",
        type="video",
        payload={
            "title": "U.S. Spacewalk 100",
            "author": "NASA",
            "video": {"id": "abc", "duration_s": (MAX_STATED_MINUTES + 1) * 60},
        },
        outlet="NASA",
    )
    facts = build_facts(version_)
    assert facts.length is None
    assert facts.length_issue == "implausible"


def test_a_length_inside_the_bounds_carries_no_issue() -> None:
    """Negative control: a real length is a length, and the record stays quiet."""
    facts = build_facts(
        version({"title": "A post", "length_hint": {"kind": "words", "value": 476}})
    )
    assert facts.length is not None
    assert facts.length_issue is None


def test_an_item_that_states_no_length_at_all_carries_no_issue() -> None:
    """Negative control: silence is not an impossible length."""
    facts = build_facts(version({"title": "A stool"}))
    assert facts.length is None
    assert facts.length_issue is None
