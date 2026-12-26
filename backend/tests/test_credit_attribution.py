"""Generic, data-driven attribution seam (owner credit policy 2026-12-26).

Red-first behaviour proof: optional plugin credit metadata, frozen source attribution,
safe URL/fallback on picture credits, default-ON operator configuration with an explicit
acknowledged private opt-out, and old stored plan wire bytes left without a credit_url key.
"""

from __future__ import annotations

import uuid
from datetime import UTC, datetime
from pathlib import Path
from typing import Any, cast

import pytest
from pydantic import ValidationError

from app.config import MIN_SECRETS_KEY_BYTES, Settings
from app.config_profiles import ConfigRefused
from app.plugins.manifest import ManifestError, load_manifest
from app.repositories.edition_sources import Source
from app.services.edition_counts import frozen_sources

VALID_KEY = "k" * MIN_SECRETS_KEY_BYTES
VALID_URL = "postgresql://user:pw@localhost:5432/dailytea"

VALID = """
id = "example"
name = "Example"
version = "1.0.0"
sdk = ">=1.0,<2.0"
produces = ["article@1"]
"""


def write(tmp_path: Path, body: str) -> Path:
    path = tmp_path / "plugin.toml"
    path.write_text(body, encoding="utf-8")
    return path


def make_settings(**overrides: Any) -> Settings:
    base: dict[str, Any] = {"database_url": VALID_URL, "secrets_key": VALID_KEY}
    return Settings(**{**base, **overrides})


def source(alias: str, name: str) -> Source:
    return Source(
        source_id=uuid.uuid4(),
        name=name,
        alias=alias,
        priority=1,
        tags=(),
    )


def test_plugin_credit_metadata_is_opt_in_and_default_off(tmp_path: Path) -> None:
    manifest = load_manifest(write(tmp_path, VALID))
    assert manifest.credit is None


def test_plugin_credit_text_and_optional_url_parse(tmp_path: Path) -> None:
    with_url = load_manifest(
        write(
            tmp_path,
            VALID + '[credit]\ntext = "Data from Example"\nurl = "https://example.org/data"\n',
        )
    )
    assert with_url.credit is not None
    assert with_url.credit.text == "Data from Example"
    assert with_url.credit.url == "https://example.org/data"

    without_url = load_manifest(write(tmp_path, VALID + '[credit]\ntext = "Data from Example"\n'))
    assert without_url.credit is not None
    assert without_url.credit.text == "Data from Example"
    assert without_url.credit.url is None


@pytest.mark.parametrize(
    "table",
    [
        '[credit]\ntext = ""\n',
        '[credit]\nurl = "https://example.org/data"\n',
        '[credit]\ntext = "Data"\nurl = "javascript:alert(1)"\n',
        '[credit]\ntext = "Data"\nurl = "data:text/html,x"\n',
        '[credit]\ntext = "Data"\nurl = "/relative"\n',
        '[credit]\ntext = "Data\\nline two"\n',
        '[credit]\ntext = "Data"\nextra = true\n',
        'credit = "Data from Example"\n',
    ],
)
def test_bad_plugin_credit_metadata_is_refused(tmp_path: Path, table: str) -> None:
    with pytest.raises(ManifestError) as caught:
        load_manifest(write(tmp_path, VALID + table))
    assert caught.value.kind == "bad_credit"


def test_frozen_sources_embed_declared_credit_and_omit_it_by_default() -> None:
    credited = source("credited", "Credited")
    plain = source("plain", "Plain")
    credits = {
        credited.source_id: {"text": "Data from Example", "url": "https://example.org/data"},
    }
    snapshot = frozen_sources(
        [credited, plain], [], {}, datetime(2026, 12, 26, tzinfo=UTC), credits=credits
    )
    assert snapshot["credited"]["credit"] == {
        "text": "Data from Example",
        "url": "https://example.org/data",
    }
    assert "credit" not in snapshot["plain"]


def test_frozen_sources_keep_text_only_credit_without_url_key() -> None:
    one = source("one", "One")
    snapshot = frozen_sources(
        [one],
        [],
        {},
        datetime(2026, 12, 26, tzinfo=UTC),
        credits={one.source_id: {"text": "Data from Example"}},
    )
    assert snapshot["one"]["credit"] == {"text": "Data from Example"}


def test_credit_config_defaults_show_everywhere() -> None:
    settings = make_settings()
    assert settings.credit_display == "show"
    assert settings.credit_placement == "all"


def test_credit_opt_out_requires_an_explicit_acknowledgement() -> None:
    with pytest.raises(ConfigRefused) as caught:
        make_settings(credit_display="hide")
    assert caught.value.code == "credit_optout_unacknowledged"
    assert "terms" in str(caught.value).lower()
    hidden = make_settings(credit_display="hide", credit_optout_acknowledged=True)
    assert hidden.credit_display == "hide"


@pytest.mark.parametrize(
    "overrides",
    [{"credit_display": "off"}, {"credit_placement": "nowhere"}],
)
def test_invalid_credit_config_is_refused(overrides: dict[str, Any]) -> None:
    with pytest.raises(ValidationError):
        make_settings(**overrides)


class _Rows:
    def __init__(self, rows: list[dict[str, object]]) -> None:
        self._rows = rows

    def mappings(self) -> list[dict[str, object]]:
        return self._rows


class _Session:
    def __init__(self) -> None:
        self.params: dict[str, object] | None = None

    async def execute(self, _statement: object, params: dict[str, object]) -> _Rows:
        self.params = params
        return _Rows(
            [
                {
                    "id": "example",
                    "credit": {"text": "Data from Example", "url": "https://example.org/data"},
                },
                {"id": "bare", "credit": {"text": "Bare credit"}},
                {"id": "none", "credit": None},
            ]
        )


@pytest.mark.asyncio()
async def test_plugin_credit_catalog_read_queries_plugin_ids_not_source_ids() -> None:
    from app.repositories.plugins import credits_for_sources

    session = _Session()
    source_id = uuid.uuid4()
    found = await credits_for_sources(cast("Any", session), plugin_ids={source_id: "example"})
    assert session.params == {"ids": ["example"]}
    assert found["example"] == {
        "text": "Data from Example",
        "url": "https://example.org/data",
    }
    assert found["bare"] == {"text": "Bare credit"}
    assert "none" not in found


def test_credit_metadata_never_enters_the_item_content_hash_fields() -> None:
    """Source credit metadata is frozen on the edition, not part of item STABLE_FIELDS."""
    from app.core.ingest_versions import STABLE_FIELDS

    assert "credit" not in STABLE_FIELDS
    assert "credit_url" not in STABLE_FIELDS
