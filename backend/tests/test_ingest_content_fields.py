"""A changed visible field must produce a new ingest version."""

from __future__ import annotations

import pytest

from app.services.ingest_store import version_row as _version_row


@pytest.mark.parametrize(
    "field",
    [
        "starts_at",
        "location",
        "image",
        "thumbnail",
        "byline",
        "author",
        "tags",
        "channel",
        "show",
        "length_hint",
        "repository",
        "version",
        "service",
        "status",
        "subtitle",
        "place",
        "badge",
    ],
)
def test_rendered_payload_change_changes_ingest_hash(field: str) -> None:
    item = {
        "external_id": "one",
        "type": "event",
        "schema_version": 1,
        "title": "A title",
        "url": "https://example.com/one",
        "payload": {field: "old"},
    }
    changed = {**item, "payload": {field: "new"}}
    assert _version_row(item)["content_hash"] != _version_row(changed)["content_hash"]


def test_schema_version_change_changes_ingest_hash() -> None:
    item = {"external_id": "one", "type": "event", "schema_version": 1, "payload": {}}
    assert (
        _version_row(item)["content_hash"]
        != _version_row({**item, "schema_version": 2})["content_hash"]
    )


def test_payload_published_at_is_distinct_from_envelope_published_at() -> None:
    item = {
        "external_id": "one",
        "type": "article",
        "schema_version": 1,
        "payload": {"published_at": "2026-01-01T00:00:00Z"},
    }
    changed = {**item, "payload": {"published_at": "2026-01-02T00:00:00Z"}}
    assert _version_row(item)["content_hash"] != _version_row(changed)["content_hash"]
