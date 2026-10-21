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

    **Always call this with `identity_config(config)`, never the whole
    config.** `config_hash` only answers "same row or a new one"; it must
    never see a field a user can edit later (docs/adr/0013).
    """
    canonical = json.dumps(config, sort_keys=True, separators=(",", ":"), default=str)
    return hashlib.sha256(canonical.encode()).hexdigest()


def identity_config(config: dict[str, Any]) -> dict[str, Any]:
    """The subset of `config` that identifies *which feed this is* — the only
    part that should ever feed `config_hash` (docs/adr/0013).

    Everything else in `config` is a setting: a user can change it (e.g. the
    RSS extraction toggles) without that being "a different source" — a
    changed `config_hash` would fork the item pool under the
    `(user_id, plugin_id, config_hash)` dedup index, losing that feed's
    history. RSS's identity is just its URL today. A second plugin needs its
    own rule here, explicit, not inferred from whatever keys happen to exist.
    """
    return {"url": config["url"]}
