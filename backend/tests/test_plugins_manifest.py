"""Manifest tests (docs/plugins.md §1, §7; TASK-0001-foundation step 6).

A manifest is the trust document: what the plugin claims to be and what it
promises. Validation failures are reported as structured ManifestErrors so
the host can record "skipped, reason X" without guessing.
"""

from __future__ import annotations

from pathlib import Path

import pytest

from app.plugins.manifest import (
    SDK_VERSION,
    ManifestError,
    load_manifest,
)

VALID = """
id = "rss"
name = "RSS / Atom feed"
version = "1.0.0"
sdk = ">=1.0,<2.0"
produces = ["article@1"]
"""


def write(tmp_path: Path, body: str) -> Path:
    p = tmp_path / "plugin.toml"
    p.write_text(body, encoding="utf-8")
    return p


@pytest.fixture()
def p(tmp_path: Path) -> Path:
    return tmp_path


def test_valid_manifest_loads_fields(p: Path) -> None:
    m = load_manifest(write(p, VALID))
    assert m.id == "rss"
    assert m.name == "RSS / Atom feed"
    assert m.version == "1.0.0"
    assert m.sdk == ">=1.0,<2.0"
    assert m.produces == ("article@1",)
    assert m.data_class == "public"
    assert m.timeout_s == 30


def test_defaults_are_documented(p: Path) -> None:
    """§1: data_class and timeout_s have the documented defaults."""
    m = load_manifest(write(p, VALID))
    assert m.data_class == "public"
    assert m.timeout_s == 30


def test_missing_required_field_is_a_structured_error(p: Path) -> None:
    with pytest.raises(ManifestError) as e:
        load_manifest(write(p, VALID.replace('sdk = ">=1.0,<2.0"\n', "")))
    assert e.value.kind == "missing_field"
    assert "sdk" in e.value.detail


def test_unknown_field_is_rejected(p: Path) -> None:
    """A typo'd field must not silently pass: fail fast, be explicit."""
    with pytest.raises(ManifestError) as e:
        load_manifest(write(p, VALID + "capabilies = []\n"))
    assert e.value.kind == "unknown_field"
    assert "capabilies" in e.value.detail


def test_bad_id_is_rejected(p: Path) -> None:
    for bad in ("Rss", "rss-feed", "rss feed", "", "a" * 64):
        with pytest.raises(ManifestError) as e:
            load_manifest(write(p, VALID.replace('id = "rss"', f'id = "{bad}"')))
        assert e.value.kind == "bad_id"


def test_bad_produces_is_rejected(p: Path) -> None:
    for bad in ('["article"]', '["Article@1"]', '["article@x"]', '["article@1.0"]'):
        with pytest.raises(ManifestError) as e:
            load_manifest(write(p, VALID.replace('produces = ["article@1"]', f"produces = {bad}")))
        assert e.value.kind == "bad_produces"


def test_bad_data_class_is_rejected(p: Path) -> None:
    with pytest.raises(ManifestError) as e:
        load_manifest(write(p, VALID + 'data_class = "private"\n'))
    assert e.value.kind == "bad_data_class"


def test_a_plugin_without_auth_has_no_provider(p: Path) -> None:
    assert load_manifest(write(p, VALID)).auth_provider is None


def test_auth_names_the_account_the_host_signs_the_plugin_in_with(p: Path) -> None:
    manifest = load_manifest(write(p, VALID + '[auth]\nprovider = "spotify"\n'))
    assert manifest.auth_provider == "spotify"


@pytest.mark.parametrize(
    ("body", "kind"),
    [
        ('[auth]\nprovider = "myspace"\n', "bad_auth"),
        ("[auth]\nprovider = 5\n", "bad_auth"),
        ("[auth]\n", "unknown_field"),
        ('[auth]\nprovider = "spotify"\nscope = "write"\n', "unknown_field"),
        ('auth = "spotify"\n', "unknown_field"),
    ],
)
def test_a_malformed_auth_table_is_rejected(p: Path, body: str, kind: str) -> None:
    with pytest.raises(ManifestError) as e:
        load_manifest(write(p, VALID + body))
    assert e.value.kind == kind


def test_sdk_range_must_include_current_sdk(p: Path) -> None:
    assert SDK_VERSION == "1.5.0"
    for spec, ok in [
        (">=1.0,<2.0", True),
        (">=1.0.0,<2.0.0", True),
        (">=1.0.0,<1.4.0", False),  # 1.4.0 (the refused kind) is outside
        (">=1.0.0,<1.3.0", False),  # 1.3.0 (with_body_html) is outside
        (">=2.0", False),
        ("<1.0", False),
        (">=0.9", True),  # no upper bound: 1.4.0 included
    ]:
        body = VALID.replace('sdk = ">=1.0,<2.0"', f'sdk = "{spec}"')
        if ok:
            assert load_manifest(write(p, body)).id == "rss"
        else:
            with pytest.raises(ManifestError) as e:
                load_manifest(write(p, body))
            assert e.value.kind == "sdk_incompatible"


def test_unreadable_file_is_a_structured_error(p: Path) -> None:
    with pytest.raises(ManifestError) as e:
        load_manifest(p / "does-not-exist.toml")
    assert e.value.kind == "unreadable"


def test_invalid_toml_is_a_structured_error(p: Path) -> None:
    with pytest.raises(ManifestError) as e:
        load_manifest(write(p, "id = "))
    assert e.value.kind == "unreadable"


# --- Config schema (docs/adr/0014) ---------------------------------------------

SCHEMA = """
{
  "type": "object",
  "properties": {
    "url": {"type": "string", "readOnly": true},
    "token": {"type": "string", "secret": true}
  }
}
"""


def with_schema(p: Path, schema: str) -> Path:
    (p / "config.schema.json").write_text(schema, encoding="utf-8")
    return write(p, VALID + '[config]\nschema = "config.schema.json"\n')


def test_config_schema_is_parsed_from_its_file(p: Path) -> None:
    m = load_manifest(with_schema(p, SCHEMA))
    assert m.config_schema is not None
    assert m.config_schema["properties"] == {
        "url": {"type": "string", "readOnly": True},
        "token": {"type": "string", "secret": True},
    }


def test_no_config_table_means_no_schema(p: Path) -> None:
    assert load_manifest(write(p, VALID)).config_schema is None


@pytest.mark.parametrize(
    "schema",
    [
        "{not json",
        '["an", "array"]',
        '{"type": "string"}',  # the root must be an object schema
        '{"type": "object", "properties": {"n": {"type": 5}}}',  # not valid JSON Schema
        '{"type": "object", "properties": {"pin": {"type": "integer", "secret": true}}}',
    ],
)
def test_a_bad_config_schema_is_a_structured_error(p: Path, schema: str) -> None:
    with pytest.raises(ManifestError) as e:
        load_manifest(with_schema(p, schema))
    assert e.value.kind == "bad_config_schema"


def test_a_missing_config_schema_file_is_a_structured_error(p: Path) -> None:
    with pytest.raises(ManifestError) as e:
        load_manifest(write(p, VALID + '[config]\nschema = "nope.json"\n'))
    assert e.value.kind == "bad_config_schema"
