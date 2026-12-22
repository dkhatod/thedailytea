"""Clean-v1 onboarding and suggested-source catalog contracts (no database)."""

from __future__ import annotations

from pathlib import Path
from typing import Any

import pytest
from pydantic import ValidationError

from app.config import MIN_SECRETS_KEY_BYTES, Settings


def make_settings(**overrides: Any) -> Settings:
    base: dict[str, Any] = {
        "database_url": "postgresql://u:p@localhost:5432/dailytea",
        "secrets_key": "k" * MIN_SECRETS_KEY_BYTES,
    }
    return Settings(**{**base, **overrides})


def write_catalog(tmp_path: Path, body: str) -> Path:
    path = tmp_path / "suggestions.toml"
    path.write_text(body, encoding="utf-8")
    return path


def test_bundled_suggestions_are_metadata_with_secret_free_follow_recipes() -> None:
    from app.core.suggested_sources import DEFAULT_CATALOG_PATH, load_suggestions_file

    entries = load_suggestions_file(DEFAULT_CATALOG_PATH)
    assert len(entries) >= 6
    assert len({entry.id for entry in entries}) == len(entries)
    assert all(entry.name and entry.description and entry.url for entry in entries)
    assert all(entry.url.startswith(("http://", "https://")) for entry in entries)
    for entry in entries:
        flat = " ".join(str(value).lower() for value in entry.config)
        assert "secret" not in flat and "password" not in flat and "api_key" not in flat
    assert {entry.plugin_id for entry in entries} >= {
        "substack",
        "rss",
        "youtube",
        "google_news",
        "web_recipe",
    }


def test_suggestions_setting_names_the_operator_file_and_validates_it(tmp_path: Path) -> None:
    from app.config import Settings as RealSettings

    assert "suggested_sources_file" in RealSettings.model_fields
    assert "TDT_SUGGESTED_SOURCES_FILE" in RealSettings.tdt_env_names()
    path = write_catalog(tmp_path, "suggestions = []\n")
    settings = make_settings(suggested_sources_file=path)
    assert settings.suggested_sources_file == path


def test_suggestions_setting_reads_the_tdt_env_name(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    path = write_catalog(tmp_path, "suggestions = []\n")
    monkeypatch.setenv("TDT_SUGGESTED_SOURCES_FILE", str(path))
    assert make_settings().suggested_sources_file == path


def entry_toml(
    *,
    entry_id: str = "one",
    url: str = "https://example.org",
    extra_config: str = "",
) -> str:
    return (
        "[[suggestions]]\n"
        f'id = "{entry_id}"\n'
        'name = "One"\n'
        'description = "A one line."\n'
        f'url = "{url}"\n'
        'plugin_id = "rss"\n'
        "[suggestions.config]\n"
        'url = "https://example.org/feed"\n'
        f"{extra_config}"
    )


@pytest.mark.parametrize(
    "body",
    [
        entry_toml(entry_id="Bad ID"),
        entry_toml(url="ftp://example.org"),
        entry_toml(extra_config='api_key = "sk-live-do-not-echo"\n'),
    ],
)
def test_an_invalid_operator_catalog_refuses_boot_without_echoing_content(
    tmp_path: Path, body: str
) -> None:
    from app.core.suggested_sources import SuggestedSourcesError, load_suggestions_file

    path = write_catalog(tmp_path, body)
    with pytest.raises(SuggestedSourcesError) as caught:
        load_suggestions_file(path)
    assert "sk-live-do-not-echo" not in str(caught.value)
    with pytest.raises(ValidationError) as invalid:
        make_settings(suggested_sources_file=path)
    assert "sk-live-do-not-echo" not in str(invalid.value)


def test_duplicate_suggestion_ids_name_the_entry_without_echoing_the_file(tmp_path: Path) -> None:
    from app.core.suggested_sources import SuggestedSourcesError, load_suggestions_file

    body = entry_toml(entry_id="same") + entry_toml(entry_id="same")
    with pytest.raises(SuggestedSourcesError, match="duplicate suggestion id"):
        load_suggestions_file(write_catalog(tmp_path, body))


def test_catalog_file_bounds_refuse_oversize_and_too_many_entries(tmp_path: Path) -> None:
    from app.core.suggested_sources import SuggestedSourcesError, load_suggestions_file

    huge = write_catalog(tmp_path, "[[suggestions]]\n" + "x" * (257 * 1024))
    with pytest.raises(SuggestedSourcesError):
        load_suggestions_file(huge)
    many = "".join(entry_toml(entry_id=f"s{i}") for i in range(201))
    with pytest.raises(SuggestedSourcesError):
        load_suggestions_file(write_catalog(tmp_path, many))


def test_openapi_has_clean_v1_onboarding_and_catalog_without_old_protocol() -> None:
    from app.main import create_app
    from tests.test_main import make_settings as make_app_settings

    spec = create_app(make_app_settings()).openapi()
    paths = spec["paths"]
    assert "/v1/onboarding/catalog" not in paths
    assert "get" not in paths.get("/v1/onboarding/paper", {})
    assert "put" in paths["/v1/onboarding/paper"]
    assert "get" in paths["/v1/source-catalog"]
    assert "post" in paths["/v1/source-catalog/{suggestion_id}/add"]
    onboarding = spec["components"]["schemas"]["OnboardingRequest"]
    assert not {"skip_setup", "selection"} & set(onboarding.get("properties", {}))
    item = spec["components"]["schemas"]["SourceCatalogItem"]
    assert "config" not in item["properties"]
    assert "feed_url" not in item["properties"]
    assert {"id", "name", "url", "plugin_id", "description"} <= set(item["properties"])
    assert "StarterSourceResponse" not in spec["components"]["schemas"]


def test_bundled_configs_match_the_shipped_plugin_schemas() -> None:
    import json

    from app.core.suggested_sources import DEFAULT_CATALOG_PATH, load_suggestions_file

    root = Path(__file__).resolve().parents[2]
    for entry in load_suggestions_file(DEFAULT_CATALOG_PATH):
        schema_path = root / "plugins" / entry.plugin_id / "config.schema.json"
        assert schema_path.is_file(), entry.plugin_id
        schema = json.loads(schema_path.read_text(encoding="utf-8"))
        from jsonschema import Draft202012Validator

        errors = list(Draft202012Validator(schema).iter_errors(entry.config))
        assert not errors, (entry.id, errors)
