"""A source can declare where its story is read, through either edition path."""

from app.api.v1.edition_entries import item_entry
from app.services.ingest_store import version_row
from tests.test_paywall import edition_row


def test_source_refresh_detects_a_changed_destination_in_the_version_it_writes():
    raw = {
        "external_id": "one",
        "type": "article",
        "schema_version": 1,
        "title": "Story",
        "url": "https://example.test/one",
        "published_at": None,
        "payload": {"body": []},
    }
    before = version_row(raw)
    after = version_row({**raw, "payload": {**raw["payload"], "open_at": "source"}})
    assert after["content_hash"] != before["content_hash"]
    assert after["payload"]["open_at"] == "source"
    assert (
        version_row({**raw, "payload": {**raw["payload"], "open_at": "source"}})["content_hash"]
        == after["content_hash"]
    )


def test_preview_carries_a_source_declared_destination():
    row = edition_row({"open_at": "source"})
    assert item_entry(row).open_at == "source"


def test_curated_read_carries_the_projected_destination_without_a_body():
    row = edition_row({})
    row["open_at"] = "source"
    assert item_entry(row).open_at == "source"


def test_invalid_or_absent_destination_defaults_to_reader():
    for value in ("other", None, {"unexpected": "source"}):
        row = edition_row({"open_at": value})
        assert item_entry(row).open_at == "reader"
