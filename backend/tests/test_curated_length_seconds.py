"""A running time is the source's own statement, to the second (G25).

The facts stated whole minutes only (`Length.value`), so a film whose source says 2206 s
printed `37 MIN` on its edge print, and no page could recover the seconds. The contract now
states the source's own second beside the minute, and two hosts read that one field:

1. **the proof sheet's edge print**, the YouTube desk's film strip (`flow/proof_sheet.py`),
   which is what the owner looks at on the 1 December night; and
2. **a Listening episode's running time**, read from the public iTunes fixture
   (`backend/tests/fixtures/sources/itunes-listening/`) — another source, another desk, and
   data only: the second consumer of the same field.

Red at the base: `Length` has no `seconds`, so the edge print has nothing but a rounded
minute and a podcast's own `mmss` cannot come from the engine.
"""

from __future__ import annotations

import json
from datetime import UTC, datetime
from pathlib import Path

from app.curated.contracts.facts import Length
from app.curated.contracts.minutes import clock_text
from app.curated.facts import StoredVersion, build_facts

FIXTURE = (
    Path(__file__).parent / "fixtures" / "sources" / "itunes-listening" / "recorded-2026-12-02.json"
)

#: A film YouTube's Data API states as `contentDetails.duration: PT36M46S`.
FILM_SECONDS = 36 * 60 + 46


def _video(payload: dict[str, object]) -> StoredVersion:
    """One stored YouTube version, as the plugin writes it."""
    return StoredVersion(
        item_id="v1",
        version_id="v1@1",
        source_id="src-yt",
        plugin_id="youtube",
        type="video",
        payload=payload,
        title="A film",
        url="https://www.youtube.com/watch?v=v1",
        published_at=datetime(2026, 12, 1, 9, 0, tzinfo=UTC),
        outlet="YouTube",
    )


def test_the_adapter_states_the_second_the_source_states() -> None:
    """`video.duration_s` is YouTube's own number: minutes stay, and the second arrives."""
    facts = build_facts(_video({"video": {"duration_s": FILM_SECONDS}}))
    assert facts.length is not None
    assert facts.length.seconds == FILM_SECONDS
    # Minutes stay available for every consumer that already read them.
    assert facts.length.value == 37
    assert facts.length.unit == "watch"
    assert facts.length.source == "stated"


def test_a_version_that_states_no_second_states_none() -> None:
    """A payload fetched without the watch page states no length at all, never a guess."""
    facts = build_facts(_video({"video": {}}))
    assert facts.length is None


def test_a_counted_minute_carries_no_second() -> None:
    """A body's counted reading minutes are not the source's statement to the second."""
    counted = Length(value=7, unit="read", source="counted")
    assert counted.seconds is None


def test_the_clock_prints_the_source_s_own_minute_and_second() -> None:
    """One printed form for a stated second: `36:46`, and the sleeve's own `48:16`."""
    assert clock_text(FILM_SECONDS) == "36:46"
    assert clock_text(2 * 60 * 60 + 3 * 60 + 5) == "123:05"
    assert clock_text(45) == "0:45"


def test_the_listening_episodes_print_the_same_second() -> None:
    """Second consumer: a podcast's running time is the same field, from another source.

    The fixture is the engine's own material (MU0, D210): the iTunes API states each
    episode in milliseconds and in the sleeve's own `mmss`. Reading the same `seconds` the
    proof sheet reads must print the sleeve's words, with no engine line for a podcast.
    """
    document = json.loads(FIXTURE.read_text(encoding="utf-8"))
    episodes = document["episodes"]
    assert len(episodes) == 10
    for episode in episodes:
        stated = Length(
            value=int(episode["minutes"]),
            unit="listen",
            source="stated",
            seconds=int(episode["ms"]) // 1000,
        )
        assert clock_text(stated.seconds or 0) == episode["mmss"], episode["title"]
