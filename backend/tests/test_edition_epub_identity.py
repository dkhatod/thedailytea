"""Frozen source plugin identity for the accessible EPUB twin."""

from __future__ import annotations

import uuid
from datetime import UTC, datetime

from app.repositories.edition_sources import Source
from app.services.edition_counts import frozen_sources
from app.services.edition_epub import _stored_version


def test_frozen_source_snapshot_records_plugin_identity() -> None:
    now = datetime(2026, 12, 24, 12, 0, tzinfo=UTC)
    source = Source(
        source_id=uuid.uuid4(),
        name="Harbour Notes",
        alias="alpha",
        priority=1,
        tags=(),
        plugin_id="rss",
    )
    snapshot = frozen_sources([source], [], {}, now)
    assert snapshot["alpha"]["plugin_id"] == "rss"


def test_stored_version_reads_frozen_plugin_identity_and_falls_back_for_old_editions() -> None:
    row: dict[str, object] = {
        "item_id": "item-1",
        "item_version_id": "version-1",
        "source_id": "source-1",
        "plugin_id": "youtube",
        "type": "article",
        "payload": {},
        "title": "Harbour note",
        "url": "https://example.test/note",
        "published_at": None,
    }
    frozen = _stored_version(
        row,
        {"source-1": {"source_id": "source-1", "name": "Harbour", "plugin_id": "rss"}},
    )
    assert frozen.plugin_id == "rss"
    old = _stored_version(row, {"source-1": {"source_id": "source-1", "name": "Harbour"}})
    assert old.plugin_id == "youtube"
