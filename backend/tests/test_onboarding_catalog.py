"""The default onboarding catalog is versioned data with working RSS URLs."""

from app.onboarding.catalog import STARTER_SET_VERSION, STARTER_SOURCES


def test_starter_set_contains_the_approved_genre_mix() -> None:
    assert STARTER_SET_VERSION == 1
    assert {source.feed_url for source in STARTER_SOURCES} == {
        "https://platformer.news/feed",
        "https://theankler.substack.com/feed",
        "https://switchedonpop.substack.com/feed",
        "https://www.blackbirdspyplane.com/feed",
        "https://newsletter.doomberg.com/feed",
        "https://velvetnoise.substack.com/feed",
    }
    assert all(source.plugin_id == "substack" for source in STARTER_SOURCES)


def test_starter_sources_have_unique_aliases_and_substack_tags() -> None:
    aliases = [source.alias for source in STARTER_SOURCES]
    assert len(aliases) == len(set(aliases))
    assert all("substack" in source.tags for source in STARTER_SOURCES)
    assert not any("politic" in source.genre.lower() for source in STARTER_SOURCES)
    assert any(source.genre == "music" for source in STARTER_SOURCES)


def test_velvet_noise_uses_its_publication_feed_not_profile_url() -> None:
    maja = next(source for source in STARTER_SOURCES if source.alias == "velvetnoise")
    assert maja.feed_url == "https://velvetnoise.substack.com/feed"


def test_every_starter_has_a_short_plain_description() -> None:
    for source in STARTER_SOURCES:
        assert 10 < len(source.description) <= 100
        assert source.description.endswith(".")
