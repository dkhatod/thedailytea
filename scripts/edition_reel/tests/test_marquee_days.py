"""The marquee days are projected from a real capture, and this test needs no corpus.

A `marquee` morning is 3-5 shows. A *trending* card states no episode, so the desk prints it
as a ranking row and the watch form route can never match it; the capture states each show's
next airing, so the aired episode is that minus one at its own instant. These falsifiers run
on a synthetic capture, so every worktree and CI guard the projection, not a local file.
"""

from __future__ import annotations

import sys
from datetime import UTC, datetime
from pathlib import Path

SCRIPTS = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(SCRIPTS))

from scenarios import _project_episode  # noqa: E402

TEMPLATE = {
    "item_id": "template",
    "version_id": "template-version",
    "plugin": "anilist",
    "source": "AniList",
    "kind": "article",
    "title": "Template",
    "url": "https://anilist.co/anime/1",
    "published_at": "2026-11-20T00:00:00+00:00",
    "facts": {"creator": None, "picture_url": None, "has_body": False},
    "payload": {"shape": "ranking", "title": "Template"},
}

SHOW = {
    "id": 195516,
    "title": {"romaji": "Kusuriya no Hitorigoto 3rd Season"},
    "bannerImage": "https://s4.anilist.co/file/anilistcdn/media/anime/banner/195516-x.jpg",
    "coverImage": {
        "medium": "https://s4.anilist.co/file/anilistcdn/media/anime/cover/medium/b195516.jpg",
        "extraLarge": "https://s4.anilist.co/file/anilistcdn/media/anime/cover/large/b195516.jpg",
        "color": "#c1a97b",
    },
    "studios": {"nodes": [{"name": "TOHO animation", "isAnimationStudio": True}]},
    "nextAiringEpisode": {"episode": 10, "airingAt": 1796392800},
}


def test_an_episode_is_the_stated_next_airing_minus_one_at_its_own_instant() -> None:
    """The projection is a derived fact about the capture, never a guess."""
    aired = datetime.fromtimestamp(SHOW["nextAiringEpisode"]["airingAt"], UTC)
    item = _project_episode(TEMPLATE, SHOW, episode=9, aired=aired)
    payload = item["payload"]
    assert payload["episode"] == 9
    assert payload["shape"] == "programme", "a ranking shape never matches the watch route"
    assert payload["media_id"] == 195516
    assert payload["airs_at"] == aired.isoformat()
    assert payload["url"].endswith("/anime/195516?episode=9")
    assert item["title"] == "Kusuriya no Hitorigoto 3rd Season: Episode 9"
    assert payload["banner_image"]["url"] == SHOW["bannerImage"]
    assert payload["studio"] == "TOHO animation"


def test_the_template_row_is_never_mutated_and_keeps_its_shape() -> None:
    """A projected row is the station's own stored-version shape, with new facts."""
    item = _project_episode(TEMPLATE, SHOW, episode=1, aired=datetime.now(UTC))
    assert TEMPLATE["payload"]["shape"] == "ranking"
    assert item["plugin"] == "anilist"
    assert item["facts"] == TEMPLATE["facts"]
    assert item["item_id"] != TEMPLATE["item_id"], "every projected row has its own id"
