"""The AniList adapter: the reader's own progress, read as a number (DK0465).

AniList is the one source that states the reader's progress, and until this task it
stated it only as a sentence ("You've watched 6."). The plugin now writes the same
facts as keys, so the adapter reads the keys first and the sentence only where an
older stored version has none. Continuity — the next episode of a show the reader
follows — is the strongest signal the editor has (ADR-0088 §6b), and it needs two
integers, not prose.

Each test is one clause: a structured payload, an old prose-only payload, a reader
who is caught up, and a reader whose progress the record does not state.
"""

from __future__ import annotations

import hashlib
import json
from datetime import UTC, datetime
from pathlib import Path

import pytest
from pydantic import ValidationError

from app.curated.contracts.common import SCHEMA_VERSION
from app.curated.contracts.facts import Creator, ItemFacts
from app.curated.facts import StoredVersion, build_facts

PUBLISHED = "2026-11-16T07:00:00+00:00"
AT = datetime(2026, 11, 16, 7, 0, tzinfo=UTC)
SAVED_DAY = (
    Path(__file__).resolve().parents[2]
    / "harness-local"
    / "corpus"
    / "real"
    / "watching-2026-11-28.json"
)


def saved_version(title_fragment: str) -> StoredVersion:
    """A real stored version from the 28 November watching capture."""
    document = json.loads(SAVED_DAY.read_text())
    item = next(i for i in document["items"] if title_fragment in i["title"])
    return StoredVersion(
        item_id=item["item_id"],
        version_id=item["version_id"],
        source_id="src-saved",
        plugin_id="anilist",
        type=item["kind"],
        title=item["title"],
        url=item["url"],
        published_at=datetime.fromisoformat(item["published_at"]),
        payload=item["payload"],
        outlet="AniList",
    )


def version(payload: dict[str, object], **overrides: object) -> StoredVersion:
    """One stored AniList version, as the service hands it to the builder."""
    data: dict[str, object] = {
        "item_id": "i1",
        "version_id": "v1",
        "source_id": "src1",
        "plugin_id": "anilist",
        "type": "article",
        "title": None,
        "url": None,
        "published_at": AT,
        "payload": payload,
        "outlet": "AniList",
    }
    data.update(overrides)
    return StoredVersion(**data)  # type: ignore[arg-type]


def structured(**overrides: object) -> dict[str, object]:
    """An episode item as the plugin writes it today: keys beside the prose."""
    payload: dict[str, object] = {
        "title": "Black Clover: Episode 7",
        "url": "https://anilist.co/anime/151807?episode=7",
        "summary": "Episode 7 of 12 aired Sat 15 Nov · 18:00. You've watched 6.",
        "published_at": PUBLISHED,
        "media_id": 151807,
        "episode": 7,
        "of": 12,
        "watched": 6,
        "aired_at": PUBLISHED,
        "image": {
            "url": "https://s4.anilist.co/file/anilistcdn/media/anime/cover/large/bx151807.jpg"
        },
    }
    payload.update(overrides)
    return payload


def prose_only(**overrides: object) -> dict[str, object]:
    """An episode stored before the keys existed: the number is in the address and
    the progress only in the sentence."""
    payload: dict[str, object] = {
        "title": "Black Clover: Episode 7",
        "url": "https://anilist.co/anime/151807?episode=7",
        "summary": "Episode 7 of 12 aired Sat 15 Nov · 18:00. You've watched 6.",
        "published_at": PUBLISHED,
        "image": {
            "url": "https://s4.anilist.co/file/anilistcdn/media/anime/cover/large/bx151807.jpg"
        },
    }
    payload.update(overrides)
    return payload


# --- The structured payload ----------------------------------------------------


def test_a_structured_episode_states_its_numbers() -> None:
    facts = build_facts(version(structured()))
    assert (facts.kind, facts.series, facts.series_id) == (
        "episode",
        "Black Clover",
        "anilist:151807",
    )
    assert (facts.episode, facts.of, facts.watched) == (7, 12, 6)


def test_the_keys_win_over_the_sentence() -> None:
    """The prose is a rendering. A key the plugin wrote is the fact."""
    payload = structured(watched=7, summary="Episode 7 of 12 aired Sat 15 Nov · 18:00.")
    assert build_facts(version(payload)).watched == 7


def test_a_caught_up_reader_states_progress_at_or_past_the_episode() -> None:
    """watched >= episode is the owner's best case: the next one is news to them."""
    facts = build_facts(version(structured(watched=7)))
    assert (facts.episode, facts.watched) == (7, 7)
    watched, episode = facts.watched, facts.episode
    assert watched is not None and episode is not None and watched >= episode


def test_progress_beyond_the_total_keeps_the_count_and_drops_the_total() -> None:
    """A rewatch can pass the total, and the total is the smaller fact: the
    contract refuses watched > of, so the count survives and `of` goes."""
    facts = build_facts(version(structured(watched=14, of=12)))
    assert (facts.watched, facts.of) == (14, None)


def test_a_structured_item_with_no_progress_key_states_none() -> None:
    """The keys are read one at a time: an edition that stated every other number
    and no progress states no progress, rather than guessing zero."""
    payload = structured(summary="Episode 7 of 12 aired Sat 15 Nov · 18:00.")
    del payload["watched"]
    assert build_facts(version(payload)).watched is None


# --- Old stored versions -------------------------------------------------------


def test_an_old_prose_only_episode_still_states_its_progress() -> None:
    """Negative control for the fallback: every stored version before this task
    has no keys, and the sentence is the only place the number exists."""
    facts = build_facts(version(prose_only()))
    assert (facts.episode, facts.of, facts.watched) == (7, 12, 6)


def test_an_old_caught_up_item_states_no_number() -> None:
    """ "You're caught up." says the reader is at the episode, not how many they
    watched before it. The engine states no number it cannot read."""
    facts = build_facts(
        version(prose_only(summary="Episode 7 of 12 aired Sat 15 Nov · 18:00. You're caught up."))
    )
    assert (facts.episode, facts.watched) == (7, None)


def test_an_old_item_with_no_progress_sentence_states_none() -> None:
    facts = build_facts(version(prose_only(summary="Episode 7 of 12 aired Sat 15 Nov · 18:00.")))
    assert facts.watched is None


def test_a_trending_title_states_no_progress() -> None:
    payload = structured(title="Black Clover", url="https://anilist.co/anime/151807")
    payload.pop("episode")
    payload.pop("of")
    payload.pop("watched")
    facts = build_facts(version(payload))
    assert (facts.kind, facts.watched) == ("article", None)


# --- The contract's law --------------------------------------------------------


def episode_facts(**overrides: object) -> ItemFacts:
    """The smallest episode the contract accepts, so a rule can be tested alone."""
    data: dict[str, object] = {
        "schema_version": "3",
        "item_id": "a1",
        "version_id": "a1@1",
        "source_id": "s1",
        "kind": "episode",
        "title": "Black Clover: Episode 7",
        "creator": Creator(creator_id="c1", name="Black Clover"),
        "series": "Black Clover",
        "series_id": "anilist:151807",
        "episode": 7,
        "of": 12,
        "language": None,
        "text_extent": "none",
    }
    data.update(overrides)
    return ItemFacts.model_validate(data)


def test_a_series_total_is_an_upper_bound_for_progress() -> None:
    assert episode_facts(watched=12).watched == 12
    with pytest.raises(ValidationError):
        episode_facts(watched=13)
    with pytest.raises(ValidationError):
        episode_facts(watched=-1)


# --- A stated programme band (ADR-0097 decisions 4 and 22) --------------------

pytestmark = pytest.mark.skipif(not SAVED_DAY.is_file(), reason="saved watching day is not local")


def test_a_declared_programme_with_entries_keeps_its_shape() -> None:
    """The Coming-up box states its rows; no single episode number is needed."""
    facts = build_facts(saved_version("Coming up on your list"))
    assert str(facts.shape) == "programme"
    assert len(facts.entries) == 2


def test_a_single_episode_item_states_the_same_facts_as_before() -> None:
    """Negative control: the guard for band rows changes no episode item."""
    facts = build_facts(saved_version("Episode 9"))
    payload = facts.model_dump(mode="json")
    digest = hashlib.sha256(
        json.dumps(payload, sort_keys=True, ensure_ascii=False, separators=(",", ":")).encode()
    ).hexdigest()
    # The pin moved with two accepted facts, not with an adapter change:
    # BL-1 raised the facts schema 11 -> 12, and the release-batch adapter now
    # states this episode as one typed Entry (the pin at 0cf6fc43 had `entries=[]`).
    # The two assertions below are the negative control: if either accepted fact
    # is removed, the digest pin must be re-measured instead of kept.
    assert facts.schema_version == SCHEMA_VERSION == "12"
    assert [entry.entry_id for entry in facts.entries] == ["anilist:195604:9"]
    assert facts.entries[0].episode == 9
    assert digest == "aaa509d1987f577fbcfe24de55233c22f26bacbe8bc02b7cc2c6e5a04f4916eb"
