"""A plugin's `config.schema.json`: validation and identity declaration rules."""

from __future__ import annotations

import json
from pathlib import Path

from jsonschema import Draft202012Validator
from jsonschema.exceptions import SchemaError

from thedailytea_sdk.errors import ManifestError


def load_config_schema(path: Path) -> dict[str, object]:
    """Parse and check a plugin's `config.schema.json` (docs/plugins.md).

    The schema drives the settings form and validates every config a user
    saves, so a broken one skips the plugin at load rather than failing later
    in front of a user. Rules beyond "valid JSON Schema": the root is an
    object schema, every `"secret": true` property is a top-level string,
    and at least one top-level `"readOnly": true` identity property must be
    required or have a default and must not be secret.
    """
    try:
        schema = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, ValueError) as e:
        raise ManifestError("bad_config_schema", f"{path.name}: {e}") from e
    if not isinstance(schema, dict) or schema.get("type") != "object":
        raise ManifestError("bad_config_schema", "root must be an object schema")
    try:
        Draft202012Validator.check_schema(schema)
    except SchemaError as e:
        raise ManifestError("bad_config_schema", f"not a valid JSON Schema: {e.message}") from e
    properties = schema.get("properties", {})
    if not isinstance(properties, dict):
        properties = {}
    for name, prop in properties.items():
        if isinstance(prop, dict) and prop.get("secret") is True and prop.get("type") != "string":
            raise ManifestError("bad_config_schema", f"secret field {name!r} must be a string")
    identity_fields = [
        name
        for name, prop in properties.items()
        if isinstance(prop, dict) and prop.get("readOnly") is True
    ]
    if not identity_fields:
        raise ManifestError(
            "missing_identity",
            'config schema must declare at least one identity field with "readOnly": true',
        )
    required = schema.get("required", [])
    required_names = set(required) if isinstance(required, list) else set()
    for name in identity_fields:
        prop = properties[name]
        if prop.get("secret") is True:
            raise ManifestError(
                "bad_config_schema", f"identity field {name!r} cannot also be secret"
            )
        if name not in required_names and "default" not in prop:
            raise ManifestError(
                "bad_config_schema",
                f"identity field {name!r} must be required or have a default",
            )
    return schema
