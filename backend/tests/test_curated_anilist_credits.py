"""The AniList adapter's credits: the maker the source names for the work itself.

A one-sheet states its studio and nothing it does not know. AniList states which studio
is the **main** one (`studios(isMain: true)`), and the plugin writes that name on the
payload (`payload.studio`). The adapter lifts it; the contract states it as
`ItemFacts.studio`, which the Watching page prints in its credit block.

The three clauses here are the whole rule: a stated name is the fact; no name is
`None`; and a payload of the wrong kind is a missing fact, never a stand-in. The name
is never the creator slot — an episode's creator is the show it belongs to.
"""

from __future__ import annotations

from datetime import UTC, datetime

import pytest

from app.curated.facts import StoredVersion, build_facts

AT = datetime(2026, 11, 29, 7, 0, tzinfo=UTC)
PUBLISHED = "2026-11-29T07:00:00+00:00"


def version(payload: dict[str, object]) -> StoredVersion:
    """One stored AniList episode version, as the service hands it to the builder."""
    return StoredVersion(
        item_id="i1",
        version_id="v1",
        source_id="AniList itsac3d",
        plugin_id="anilist",
        type="article",
        title="Black Clover Season 2: Episode 9",
        url="https://anilist.co/anime/195604?episode=9",
        published_at=AT,
        payload=payload,
        outlet="AniList itsac3d",
    )


def watched(**overrides: object) -> dict[str, object]:
    """An aired episode as the plugin writes it: the prose, the numbers, the credits.

    The studio and the native title are the two keys S1 added to a real day's payload;
    everything else is the shape DK0465 landed.
    """
    payload: dict[str, object] = {
        "title": "Black Clover Season 2: Episode 9",
        "url": "https://anilist.co/anime/195604?episode=9",
        "summary": "Episode 9 aired Sat 29 Nov · 09:00. You've watched 8.",
        "published_at": PUBLISHED,
        "shape": "programme",
        "source_name": "AniList",
        "media_id": 195604,
        "episode": 9,
        "watched": 8,
        "aired_at": PUBLISHED,
        "titles": {"english": "Black Clover Season 2", "native": "ブラッククローバー 第2期"},
        "studio": "Studio Pierrot",
        "image": {
            "url": "https://s4.anilist.co/file/anilistcdn/media/anime/cover/large/bx195604.jpg"
        },
    }
    payload.update(overrides)
    return payload


def test_an_episode_states_the_studio_its_source_names() -> None:
    """The name is the source's own word, printed as it stands."""
    facts = build_facts(version(watched()))
    assert facts.studio == "Studio Pierrot"


def test_an_episode_states_the_native_title_beside_it() -> None:
    """Native title and studio travel together: both are the poster's credits."""
    facts = build_facts(version(watched()))
    assert facts.native_title == "ブラッククローバー 第2期"


def test_a_show_whose_source_names_no_studio_states_none() -> None:
    """Absent is a fact. The 28 November capture's shorts state a producer, not a
    maker (`isAnimationStudio: false`), and the plugin writes no `studio` key."""
    payload = watched()
    del payload["studio"]
    assert build_facts(version(payload)).studio is None


@pytest.mark.parametrize("wrong", ["", "   ", 3, True, None, {"name": "OLM"}, ["OLM"]])
def test_a_studio_key_of_the_wrong_kind_states_none(wrong: object) -> None:
    """A payload is not trusted: a drifted key is a missing fact, never a stand-in."""
    assert build_facts(version(watched(studio=wrong))).studio is None


def test_the_studio_is_never_the_episodes_creator() -> None:
    """The paper's creator slot names the show; the studio is a separate credit."""
    facts = build_facts(version(watched()))
    assert facts.creator.name == "Black Clover Season 2"
    assert facts.studio == "Studio Pierrot"


def test_the_episodes_own_band_row_states_the_same_credits() -> None:
    """The flow prints a band's credits from its ROW, so the row states them too.

    `flow/form_primitives._native` and `_meta(studio=True)` read `Entry` rows, and an aired
    episode's band is built from the row this adapter writes. Before this clause that row
    stated no title and no studio, so the page had the facts and still printed nothing.
    """
    facts = build_facts(version(watched()))
    (row,) = facts.entries
    assert row.titles.native == "ブラッククローバー 第2期"
    assert row.studio == "Studio Pierrot"


def test_a_coming_up_box_row_states_its_own_native_title() -> None:
    """The box's rows carry the same credits: a card of what is to come is a card."""
    box: dict[str, object] = {
        "title": "Coming up on your list",
        "url": "https://anilist.co/user/reader/animelist?coming=2026-11-30",
        "summary": "1 episode airs in the next 7 days.",
        "published_at": "2026-11-30T00:00:00-05:00",
        "shape": "programme",
        "next": [
            {
                "media_id": 195604,
                "series": "Black Clover Season 2",
                "episode": 10,
                "airs_at": "2026-12-05T14:00:00+00:00",
                "titles": {
                    "english": "Black Clover Season 2",
                    "native": "ブラッククローバー 第2期",
                },
                "studio": "Studio Pierrot",
            }
        ],
    }
    facts = build_facts(version(box))
    assert facts.entries[0].titles.native == "ブラッククローバー 第2期"
    assert facts.entries[0].studio == "Studio Pierrot"
