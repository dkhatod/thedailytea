"""One stored item version, as the facts builder is handed it."""

from __future__ import annotations

from collections.abc import Mapping
from dataclasses import dataclass
from datetime import datetime
from typing import Any


@dataclass(frozen=True)
class StoredVersion:
    """One stored item version, and the source facts that sit beside it.

    `payload` is the plugin's own JSON, unread by the contract. `outlet` is the
    source's name as the owner gave it, which is the publication the page
    prints — a plugin that stores the publisher's own name (a feed's channel
    title, an archive's publication) should fill it from there instead.
    """

    item_id: str
    version_id: str
    source_id: str
    plugin_id: str
    type: str
    payload: Mapping[str, Any]
    schema_version: int = 1
    title: str | None = None
    url: str | None = None
    published_at: datetime | None = None
    outlet: str | None = None
    stated_name: str | None = None
