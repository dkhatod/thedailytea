"""The owner's short entry: record why, keep the words, name the source (23 Nov).

A page frame that leaves too little prose must not drop the item or print a full page.
The reason is one structured field on `ItemFacts`, read at the mode decision; the pointer
is built from the source the facts already state. No prose reason is invented.
"""

from __future__ import annotations

from dataclasses import replace
from datetime import UTC, datetime

from app.curated.contracts.common import Reason
from app.curated.contracts.facts import BodyBlock
from app.curated.editor import PRESETS
from app.curated.editor.modes import mode_of
from app.curated.facts import StoredVersion, build_facts
from app.curated.flow.pieces import item_words
from app.curated.styles import load_style

AT = datetime(2026, 11, 16, 7, 0, tzinfo=UTC)


def short_version() -> StoredVersion:
    """A body that is only the fetched page's frame plus one real sentence."""
    return StoredVersion(
        item_id="short-1",
        version_id="short-v1",
        source_id="news",
        plugin_id="rss",
        type="article",
        payload={
            "title": "A council vote",
            "url": "https://news.example.test/council-vote",
            "author": "Ana Ruiz",
            "summary": "",
            "body": [
                {"kind": "paragraph", "text": "SportsExpand"},
                {"kind": "paragraph", "text": "GadgetsCloseGadgets"},
                {"kind": "paragraph", "text": "FollowFollow"},
                {"kind": "paragraph", "text": "See All Gadgets"},
                {"kind": "paragraph", "text": "The mayor resigned on Tuesday."},
            ],
        },
        title="A council vote",
        url="https://news.example.test/council-vote",
        published_at=AT,
        outlet="News",
    )


def test_the_short_entry_reason_is_recorded_once_on_the_facts() -> None:
    facts = build_facts(short_version())
    assert facts.unrecoverable == Reason(
        kind="facts",
        code="body.unrecoverable",
        params={"kept_words": 5, "removed_blocks": 1},
    )
    assert facts.body == []
    assert facts.length is None


def test_the_short_entry_names_its_source_and_keeps_the_surviving_sentence() -> None:
    facts = build_facts(short_version())
    assert facts.title == "A council vote"
    assert "The mayor resigned on Tuesday." in (facts.deck or "")
    assert "Read it at News." in (facts.deck or "")


def test_the_pointer_reaches_the_flow_slot_the_notice_prints() -> None:
    facts = build_facts(short_version())
    assert item_words(load_style(), facts)["item.deck"] == facts.deck
    assert "Read it at News." in str(item_words(load_style(), facts)["item.deck"])


def test_a_bare_domain_is_not_a_reader_facing_source_pointer() -> None:
    """Judge1 routing 7: a domain or feed slug never prints as the publisher."""
    facts = build_facts(replace(short_version(), outlet=None))
    assert facts.source_name_kind == "domain"
    assert "news.example.test" not in (facts.deck or "")


def test_the_recorded_reason_chooses_the_notice_even_with_a_full_preset() -> None:
    facts = build_facts(short_version())
    assert mode_of(facts, PRESETS["Weekend"], remaining_minutes=60) == "notice"


def test_the_notice_is_chosen_from_the_field_not_from_an_empty_body() -> None:
    """Negative control: the decision reads the recorded fact, not a side effect."""
    facts = build_facts(short_version())
    with_body = facts.model_copy(
        update={"body": [BodyBlock(kind="paragraph", text="The council met again.", words=5)]}
    )
    assert mode_of(with_body, PRESETS["Weekend"], remaining_minutes=60) == "notice"


def test_a_whole_article_states_no_short_entry_reason() -> None:
    version = short_version()
    payload = dict(version.payload)
    payload["body"] = [
        {"kind": "paragraph", "text": "The council approved the budget after a long debate."},
        {"kind": "paragraph", "text": "The mayor said the vote would be published on Tuesday."},
    ]
    facts = build_facts(replace(version, payload=payload))
    assert facts.unrecoverable is None
    assert facts.body
