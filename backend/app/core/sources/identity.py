"""Source identity: which config keys decide that two follows are one source.

Pure functions; services call these before writing (docs/plugins.md).
"""

from __future__ import annotations

import hashlib
import json
from collections.abc import Mapping
from typing import Any


def config_hash(config: dict[str, Any]) -> str:
    """Stable hash of a source config, for the `(user_id, plugin_id, config_hash)` index.

    Canonical JSON (sorted keys, no whitespace), the same shape as
    `app.core.ingest_versions.content_hash`, so key order never makes two
    follows of the same feed look different.

    **Always call this with `identity_config(config)`, never the whole
    config.** `config_hash` only answers "same row or a new one"; it must
    never see a field a user can edit later (docs/plugins.md).
    """
    canonical = json.dumps(config, sort_keys=True, separators=(",", ":"), default=str)
    return hashlib.sha256(canonical.encode()).hexdigest()


# Which config keys identify a source, per plugin. Explicit, keyed by the
# plugin: a rule inferred from "whatever keys happen to be present" silently
# picks a field when a plugin renames one (docs/plugins.md).
IDENTITY_KEYS: Mapping[str, tuple[str, ...]] = {
    "rss": ("url",),
    # Same key as RSS, so a source moved from `rss` keeps its config_hash (ADR-0043).
    "substack": ("url",),
    "all_events": ("city",),
    # One source per AniList user; which parts it prints are settings (ADR-0045).
    "anilist": ("username",),
    # One source per channel/playlist address; the API key is a secret, not identity (ADR-0046).
    "youtube": ("url",),
    # One source per topic or search; the edition is a setting (ADR-0078).
    "google_news": ("feed",),
    # A recipe's identity is the page and its item selector: two different
    # lists on one page can be two sources (ADR-0069).
    "web_recipe": ("url", "items"),
    # One source per connected Spotify account; its parts are settings (ADR-0118).
    "spotify": ("connection_id",),
}


def identity_config(plugin_id: str, config: dict[str, Any]) -> dict[str, Any]:
    """The subset of `config` that identifies *which source this is* — the only
    part that should ever feed `config_hash` (docs/plugins.md).

    Everything else in `config` is a setting: a user can change it (e.g. the
    RSS extraction toggles, an events window) without that being "a different
    source" — a changed `config_hash` would fork the item pool under the
    `(user_id, plugin_id, config_hash)` dedup index, losing that source's
    history.

    The rule is per plugin and explicit (`IDENTITY_KEYS`): RSS's identity is
    its URL; AllEvents' is its city (one source per city). A plugin with no
    rule is a programming error, not a silent hash of whatever the caller sent.
    """
    keys = IDENTITY_KEYS.get(plugin_id)
    if keys is None:
        raise ValueError(f"no identity rule for plugin {plugin_id!r}")
    missing = [key for key in keys if key not in config]
    if missing:
        raise ValueError(f"plugin {plugin_id!r} identity needs {missing!r}")
    return {key: config[key] for key in keys}
