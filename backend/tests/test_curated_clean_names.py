"""A credit prints a stated name, else the literal URL domain, never the owner's label.

The three label shapes below are synthetic forms of the 19 labels in the private
corpus. No corpus text is copied here.
"""

from __future__ import annotations

import re
from datetime import UTC, datetime

import pytest

from app.curated.facts import StoredVersion, build_facts

AT = datetime(2026, 11, 16, 7, 0, tzinfo=UTC)
STORY = "The harbour board approved the repair budget on Tuesday."
LABEL_SHAPES = ("harbourfeed", "Video HarbourNews", "Archive harbouruser")
URL = "https://www.harbour-news.test/story"


def version(
    label: str,
    payload: dict[str, object] | None = None,
    *,
    url: str | None = URL,
    plugin: str = "rss",
    behaviours: frozenset[str] = frozenset(),
) -> StoredVersion:
    body: dict[str, object] = {
        "title": "A harbour repair",
        "url": url,
        "body": [{"kind": "paragraph", "text": STORY}],
    }
    if payload:
        body.update(payload)
    return StoredVersion(
        item_id="clean-name",
        version_id="clean-name-v1",
        source_id=label,
        plugin_id=plugin,
        type="video" if plugin == "youtube" else "article",
        payload=body,
        title="A harbour repair",
        url=url,
        published_at=AT,
        outlet=label,
        behaviours=behaviours,
    )


def slug_like(name: str) -> bool:
    return bool(
        re.fullmatch(r"[a-z0-9]+(?:[-_][a-z0-9]+)+", name)
        or re.fullmatch(r"[a-z0-9]+", name)
        or re.match(r"(?:Video|Archive)\s+[a-z0-9]+", name)
    )


@pytest.mark.parametrize("label", LABEL_SHAPES)
def test_a_source_label_is_not_the_publisher_name(label: str) -> None:
    facts = build_facts(version(label))
    assert facts.source_name is not None
    assert facts.source_name != label
    assert not slug_like(facts.source_name)


def test_the_literal_url_domain_is_the_fallback_name() -> None:
    facts = build_facts(version("harbourfeed"))
    assert facts.source_name == "harbour-news.test"


def test_a_source_with_no_name_and_no_url_prints_no_source_line() -> None:
    facts = build_facts(version("harbourfeed", url=None))
    assert facts.source_name is None


def test_a_youtube_channel_name_states_the_publisher() -> None:
    facts = build_facts(
        version(
            "Video HarbourNews",
            {"video": {"id": "abc123", "channel_title": "Harbour News"}},
            plugin="youtube",
            behaviours=frozenset({"own_channel"}),
        )
    )
    assert facts.source_name == "Harbour News"


def test_a_name_the_plugin_states_beats_the_url_domain() -> None:
    facts = build_facts(version("harbourfeed", {"source_name": "Harbour News"}))
    assert facts.source_name == "Harbour News"
