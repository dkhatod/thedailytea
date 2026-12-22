"""Optional source examples exercise diverse platforms, not just the default feeds."""

from app.services.onboarding_setup import starter_catalog


def test_catalog_offers_varied_sources_as_well_as_existing_starters() -> None:
    catalog = starter_catalog()
    assert {source.plugin_id for source in catalog} >= {
        "substack",
        "youtube",
        "google_news",
        "web_recipe",
    }
    assert any("EthosLab" in source.feed_url for source in catalog)
    assert any("smittenkitchen.com" in source.feed_url for source in catalog)
    assert len({source.alias for source in catalog}) == len(catalog)


def test_every_optional_example_matches_its_plugin_schema() -> None:
    import json
    from pathlib import Path

    from jsonschema import Draft202012Validator

    root = Path(__file__).resolve().parents[2]
    for source in starter_catalog():
        if source.config is None:
            continue
        schema = json.loads(
            (root / "plugins" / source.plugin_id / "config.schema.json").read_text()
        )
        errors = list(Draft202012Validator(schema).iter_errors(source.config))
        assert not errors, (source.alias, errors)


async def test_catalog_endpoint_exposes_selectable_plugin_config() -> None:
    from app.api.v1.onboarding_catalog import get_onboarding_catalog

    catalog = await get_onboarding_catalog(user=None)  # type: ignore[arg-type]
    by_alias = {source.alias: source for source in catalog}
    assert by_alias["ethoslab"].plugin_id == "youtube"
    assert by_alias["ethoslab"].config == {"url": "https://www.youtube.com/user/EthosLab"}
    assert by_alias["news-space"].config == {"feed": "search:space exploration"}
    assert by_alias["smitten-kitchen"].plugin_id == "web_recipe"
    assert by_alias["platformer"].config is None


def test_default_tags_match_the_plugin_kind_vocabulary() -> None:
    import tomllib
    from pathlib import Path

    from app.onboarding.configured_defaults import CONFIGURED_DEFAULTS
    from app.services.sources import kind_tags

    root = Path(__file__).resolve().parents[2]
    for source in CONFIGURED_DEFAULTS:
        manifest = tomllib.loads((root / "plugins" / source.plugin_id / "plugin.toml").read_text())
        assert list(source.tags) == [source.plugin_id, *kind_tags(manifest["produces"])]
