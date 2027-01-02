"""Config schema identity declaration rules, at manifest load and in the host."""

from __future__ import annotations

import json
from pathlib import Path
from unittest.mock import AsyncMock, MagicMock

import pytest

from app.plugins.host import PluginHost
from app.services.plugin_schema import plugin_config_schema
from thedailytea_sdk.manifest import ManifestError, load_manifest

VALID = """
id = "demo"
name = "Demo"
version = "1.0.0"
sdk = ">=1.0,<2.0"
produces = ["article@1"]
"""


def with_schema(tmp_path: Path, schema: object) -> Path:
    (tmp_path / "config.schema.json").write_text(json.dumps(schema), encoding="utf-8")
    path = tmp_path / "plugin.toml"
    path.write_text(VALID + '[config]\nschema = "config.schema.json"\n', encoding="utf-8")
    return path


def test_a_config_schema_without_an_identity_field_is_refused_at_load(tmp_path: Path) -> None:
    schema = {
        "type": "object",
        "required": ["handle"],
        "properties": {"handle": {"type": "string"}},
    }
    with pytest.raises(ManifestError) as e:
        load_manifest(with_schema(tmp_path, schema))
    assert e.value.kind == "missing_identity"
    assert "readOnly" in e.value.detail


@pytest.mark.parametrize(
    "property_schema, detail",
    [
        ({"type": "string", "readOnly": True}, "required"),
        ({"type": "string", "readOnly": True, "secret": True}, "secret"),
    ],
)
def test_a_malformed_identity_field_is_refused_at_load(
    tmp_path: Path, property_schema: dict[str, object], detail: str
) -> None:
    schema = {
        "type": "object",
        "properties": {"handle": property_schema, "limit": {"type": "integer"}},
    }
    with pytest.raises(ManifestError) as e:
        load_manifest(with_schema(tmp_path, schema))
    assert e.value.kind == "bad_config_schema"
    assert detail in e.value.detail


def test_a_read_only_identity_field_with_a_default_is_valid(tmp_path: Path) -> None:
    schema = {
        "type": "object",
        "properties": {"url": {"type": "string", "readOnly": True, "default": "https://a"}},
    }
    manifest = load_manifest(with_schema(tmp_path, schema))
    assert manifest.config_schema is not None


def test_the_host_skips_a_plugin_without_a_declared_identity(tmp_path: Path) -> None:
    builtin = tmp_path / "builtin"
    folder = builtin / "noidentity"
    (folder / "noidentity").mkdir(parents=True)
    (folder / "noidentity" / "__init__.py").write_text(
        "async def fetch(ctx, config):\n    return []\n", encoding="utf-8"
    )
    (folder / "plugin.toml").write_text(
        VALID.replace('id = "demo"', 'id = "noidentity"') + '[config]\nschema = "schema.json"\n',
        encoding="utf-8",
    )
    (folder / "schema.json").write_text(
        '{"type":"object","properties":{"handle":{"type":"string"}}}', encoding="utf-8"
    )
    loaded, skipped = PluginHost(builtin).discover()
    assert loaded == []
    assert len(skipped) == 1
    assert skipped[0].reason.startswith("missing_identity:")


async def test_a_builtin_schema_is_read_from_disk_before_the_worker_writes_the_catalog() -> None:
    session = AsyncMock()
    row = MagicMock()
    row.scalar_one_or_none.return_value = None
    session.execute.return_value = row
    schema = await plugin_config_schema(session, "rss")
    assert schema is not None
    assert schema["properties"]["url"]["readOnly"] is True
