"""Source configuration rules (docs/plugins.md §4).

Pure functions: no database, no network. Services call these before writing.
"""

from __future__ import annotations

import hashlib
import json
from typing import Any

from app.core.errors import AppError


class InvalidSourceError(AppError):
    """The user-supplied source could not be turned into a valid config."""

    code = "invalid_source"
    http_status = 422


def config_hash(config: dict[str, Any]) -> str:
    """Stable hash of a source config, for the `(user_id, plugin_id, config_hash)` index.

    Canonical JSON (sorted keys, no whitespace), the same shape as
    `app.composition.versions.content_hash`, so key order never makes two
    follows of the same feed look different.
    """
    canonical = json.dumps(config, sort_keys=True, separators=(",", ":"), default=str)
    return hashlib.sha256(canonical.encode()).hexdigest()
