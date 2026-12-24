"""Source identity: which config keys decide that two follows are one source.

The plugin's config.schema.json owns identity: every top-level property marked
"readOnly": true identifies a source (docs/plugins.md). Pure functions; services
pass the loaded schema before writing.
"""

from __future__ import annotations

import hashlib
import json
from typing import Any

from app.core.errors import AppError
from app.core.sources.settings import InvalidConfigError, read_only_fields


class IdentityNotDeclaredError(AppError):
    """The plugin's config schema declares no readOnly identity field."""

    code = "plugin_identity_missing"
    http_status = 422

    def __init__(self, plugin_id: str) -> None:
        super().__init__(f"plugin {plugin_id!r} declares no identity fields")
        self.errors = [{"field": plugin_id, "code": "identity_missing"}]


def config_hash(config: dict[str, Any]) -> str:
    """Stable canonical hash of a source's identity config."""
    canonical = json.dumps(config, sort_keys=True, separators=(",", ":"), default=str)
    return hashlib.sha256(canonical.encode()).hexdigest()


def identity_keys(schema: dict[str, Any] | None) -> tuple[str, ...]:
    """The config keys that identify a source: the schema's readOnly fields."""
    if not isinstance(schema, dict):
        return ()
    return tuple(sorted(read_only_fields(schema)))


def identity_config(
    plugin_id: str, schema: dict[str, Any] | None, config: dict[str, Any]
) -> dict[str, Any]:
    """The subset of config that identifies which source this is."""
    keys = identity_keys(schema)
    if not keys:
        raise IdentityNotDeclaredError(plugin_id)
    missing = [key for key in keys if key not in config]
    if missing:
        raise InvalidConfigError([{"field": key, "code": "required"} for key in missing])
    return {key: config[key] for key in keys}
