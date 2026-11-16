"""Events state their start and location without inventing missing facts."""

from datetime import datetime

from app.curated.facts import StoredVersion, build_facts


def test_event_reads_stated_start_and_location() -> None:
    version = StoredVersion(
        item_id="i", version_id="v", source_id="s", plugin_id="all_events", type="event",
        title="A show", outlet="Events", payload={
            "starts_at": "2026-11-16T19:00:00-05:00", "location": "Town &amp; Hall",
        },
    )
    facts = build_facts(version)
    assert facts.kind == "event"
    assert facts.when is not None and facts.when.kind == "starts"
    assert facts.when.at == datetime.fromisoformat("2026-11-16T19:00:00-05:00")
    assert facts.place == "Town & Hall"
    assert facts.length is None


def test_recorded_listing_preserves_event_facts() -> None:
    from datetime import UTC
    from pathlib import Path

    from app.plugins.host import PluginHost

    root = Path(__file__).resolve().parents[2]
    plugins, _ = PluginHost(root / "plugins").discover()
    plugin = next(p for p in plugins if p.manifest.id == "all_events")
    html = (root / "backend/tests/fixtures/all_events/listing.html").read_text()
    items = plugin.module.extract_events(html, datetime(2026, 10, 31, 12, tzinfo=UTC))
    assert items
    for item in items:
        facts = build_facts(StoredVersion(
            item_id=item["external_id"], version_id="v", source_id="s",
            plugin_id="all_events", type="event", title=item["title"],
            outlet="Events", payload=item["payload"],
        ))
        assert facts.kind == "event"
        if item["payload"]["starts_at"]:
            assert facts.when is not None and facts.when.kind == "starts"
            assert facts.when.at == datetime.fromisoformat(item["payload"]["starts_at"])
        else:
            assert facts.when is None
        assert facts.place == item["payload"]["location"]


def test_event_rejects_unzoned_or_invalid_start() -> None:
    for raw in ("2026-11-16T19:00:00", "not-a-date", 42, None):
        facts = build_facts(StoredVersion(
            item_id="i", version_id="v", source_id="s", plugin_id="all_events",
            type="event", title="A show", outlet="Events",
            payload={"starts_at": raw, "location": "Hall\x00 &amp; Park"},
        ))
        assert facts.when is None
        assert facts.place == "Hall & Park"
