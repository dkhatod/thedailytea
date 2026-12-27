"""The curated facts registry covers every source adapter the paper reads."""

from __future__ import annotations

from app.curated.facts import ADAPTERS


def test_every_source_the_paper_reads_has_an_adapter() -> None:
    """A source without an adapter is a source the engine cannot print."""
    assert set(ADAPTERS) == {
        "substack",
        "rss",
        "youtube",
        "anilist",
        "taizen",
        "all_events",
        "web_recipe",
        "music_releases",
    }
