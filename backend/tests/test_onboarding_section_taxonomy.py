"""Declarative onboarding source-to-section taxonomy and followed-section style."""

from __future__ import annotations

from app.curated.editor.topic_desks import style_for_followed_topics
from app.curated.styles import load_style
from app.onboarding.catalog import STARTER_SOURCES
from app.onboarding.configured_defaults import CONFIGURED_DEFAULTS
from app.services.source_sections import (
    default_section,
    style_for_followed_sources,
    topic_word_for_desk,
)


def _choice(plugin_id: str, *, tags: tuple[str, ...] = (), genre: str | None = None, config=None):
    return default_section(plugin_id=plugin_id, tags=tags, genre=genre, config=config)


def test_every_catalog_and_configured_source_maps_to_a_defined_section_path() -> None:
    style = load_style("magazine")
    expected = {
        "platformer": ("technology", "news"),
        "the-ankler": ("entertainment", "news"),
        "switched-on-pop": ("listening", None),
        "blackbirdspyplane": ("topic-culture", "news"),
        "doomberg": ("business", "news"),
        "velvetnoise": ("long_reads", None),
        "ethoslab": ("youtube", "watching"),
        "super-eyepatch-wolf": ("youtube", "watching"),
        "michael-reeves": ("youtube", "watching"),
        "optimum": ("youtube", "watching"),
        "nevertoosmall": ("youtube", "watching"),
        "news-space": ("topic-space-exploration", "news"),
        "the-verge": ("technology", "news"),
        "smitten-kitchen": ("practical", None),
    }
    sources = (*STARTER_SOURCES, *CONFIGURED_DEFAULTS)
    for source in sources:
        choice = _choice(
            source.plugin_id, tags=source.tags, genre=source.genre, config=source.config
        )
        assert (choice.section, choice.parent) == expected[source.alias], source.alias
        known = style.desk_row(choice.section) is not None
        generated = choice.section.startswith("topic-") and choice.parent == "news"
        assert known or generated, source.alias


def test_later_sources_map_by_plugin_tags_and_genre_with_honest_more_fallback() -> None:
    cases = [
        (_choice("music_releases", tags=("album",)), ("listening", None)),
        (_choice("spotify"), ("listening", None)),
        (_choice("all_events", tags=("event",)), ("local", None)),
        (_choice("concerts", tags=("event",)), ("local", None)),
        (_choice("anilist"), ("anime", None)),
        (_choice("web_recipe", tags=("food",)), ("practical", None)),
        (_choice("google_news", config={"feed": "topic:WORLD"}), ("world", "news")),
        (_choice("google_news", config={"feed": "topic-id:opaque"}), ("news", None)),
        (_choice("rss", tags=("feed", "article")), ("news", None)),
        (
            _choice("substack", tags=("substack", "article"), genre="books and essays"),
            ("long_reads", None),
        ),
        (
            _choice("substack", tags=("substack", "article"), genre="culture"),
            ("topic-culture", "news"),
        ),
        (_choice("substack", tags=("substack", "article")), ("more", None)),
        (_choice("mystery", tags=("unclassified",), genre="unknown things"), ("more", None)),
    ]
    for choice, expected in cases:
        assert (choice.section, choice.parent) == expected


def test_followed_style_keeps_present_categories_their_parents_and_the_fallback() -> None:
    base = load_style("magazine")
    style = style_for_followed_sources(
        base,
        ("technology", "culture"),
        ("youtube", "technology", "topic-culture"),
    )
    ids = {row.id for row in style.desks}
    assert ids == {"news", "technology", "topic-culture", "watching", "youtube", "more"}
    youtube = style.desk_row("youtube")
    assert youtube is not None and youtube.parent == "watching" and youtube.name == "YouTube"
    culture = style.desk_row("topic-culture")
    assert culture is not None and culture.parent == "news" and culture.name == "Culture"
    more = style.desk_row("more")
    assert more is not None and more.fallback


def test_a_paper_with_only_an_unknown_source_keeps_more_and_drops_other_sections() -> None:
    base = load_style("magazine")
    style = style_for_followed_sources(base, (), ("more",))
    assert [row.id for row in style.desks] == ["more"]
    assert style.form_routes == ()


def test_followed_style_does_not_filter_an_unclassified_paper() -> None:
    base = load_style("magazine")
    unfiltered = style_for_followed_topics(base, ())
    for desks in ((), (None,), ("Not a section",)):
        style = style_for_followed_sources(base, (), desks)
        assert [row.id for row in style.desks] == [row.id for row in unfiltered.desks]


def test_topic_word_for_a_style_desk_reads_the_style_claims_and_generated_id() -> None:
    base = load_style("magazine")
    assert topic_word_for_desk(base, "technology") == "technology"
    assert topic_word_for_desk(base, "topic-culture") == "culture"
    assert topic_word_for_desk(base, "youtube") is None
    assert topic_word_for_desk(base, None) is None
