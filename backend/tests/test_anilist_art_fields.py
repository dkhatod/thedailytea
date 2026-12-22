"""The art facts carried by an aired AniList episode item.

The AIRING answer here is a minimal tracked extract from the 13-show capture
(`harness-local/corpus/anilist/2026-11-28-watching.json`), with synthetic
extremes: 26 relations, a 120-character romaji-only title, a low-resolution
banner and an extra studio that shares a name but not an id with OLM. `studios`
here is the answer to `studios(isMain: true)`, which is all the plugin asks for;
the duplicate id and the producer-only studio are the extremes that keep the
rule honest.
"""

from __future__ import annotations

import json
from pathlib import Path

import httpx2 as httpx
import pytest

from app.plugins.host import PluginHost
from tests.feeds import REPO_ROOT
from tests.test_plugin_anilist import FakeAniList, by_id, ok

FIXTURE = Path(REPO_ROOT) / "backend/tests/fixtures/anilist/airing.json"
RAW = json.loads(FIXTURE.read_text(encoding="utf-8"))
LONG_TITLE = RAW["data"]["Page"]["airingSchedules"][2]["media"]["title"]["romaji"]
CONFIG = {"username": "reader", "trending_anime": False}
ART_TYPES = {"PARENT", "PREQUEL", "SEQUEL", "SOURCE"}

WATCHING = {
    "MediaListCollection": {
        "lists": [
            {
                "entries": [
                    {"progress": 12, "media": {"id": 195516, "isAdult": False}},
                    {"progress": 3, "media": {"id": 218532, "isAdult": False}},
                    {"progress": 2, "media": {"id": 188034, "isAdult": False}},
                ]
            }
        ]
    }
}


class RecordingAniList(FakeAniList):
    """The fake plus the exact query text sent, so widening is proved."""

    def __init__(self, **overrides: httpx.Response) -> None:
        super().__init__(**overrides)
        self.queries: list[str] = []

    def handler(self, request: httpx.Request) -> httpx.Response:
        self.queries.append(json.loads(request.content)["query"])
        return super().handler(request)


@pytest.fixture(scope="module")
def anilist():
    loaded, skipped = PluginHost(REPO_ROOT / "plugins").discover()
    assert skipped == []
    return next(p for p in loaded if p.manifest.id == "anilist").module


async def fetch_art(anilist):
    web = RecordingAniList(
        list=ok(WATCHING), airing=httpx.Response(200, content=FIXTURE.read_bytes())
    )
    items = by_id(await anilist.fetch(web.ctx(), CONFIG))
    assert web.kinds() == ["list", "airing"]  # no second source, no art-only request
    assert all(item["schema_version"] == 1 for item in items.values())
    return items, web


async def test_episode_items_carry_the_art_facts(anilist) -> None:
    items, web = await fetch_art(anilist)
    assert sorted(items) == ["episode:188034:2", "episode:195516:12", "episode:218532:3"]
    payload = items["episode:195516:12"]["payload"]
    assert payload["banner"] == (
        "https://s4.anilist.co/file/anilistcdn/media/anime/banner/195516-B5M0cPaQbQXI.jpg"
    )
    assert payload["titles"] == {
        "english": "The Apothecary Diaries Season 3",
        "romaji": "Kusuriya no Hitorigoto 3rd Season",
        "native": "薬屋のひとりごと 第3期",
    }
    assert payload["cover_color"] == "#e4a128"
    assert payload["image"]  # the cover is unchanged
    query = web.queries[-1]
    for field in (
        "native",
        "bannerImage",
        "color",
        "relations",
        "studios(isMain: true)",
        "isAnimationStudio",
    ):
        assert field in query
    assert "extraLarge" not in query
    assert "(isAnimationStudio:" not in query  # AniList rejects that argument


async def test_relations_keep_art_types_and_cap_at_eight(anilist) -> None:
    items, _ = await fetch_art(anilist)
    relations = items["episode:195516:12"]["payload"]["relations"]
    assert len(relations) == 8
    assert all(r["relation_type"] in ART_TYPES for r in relations)
    assert [r["media_id"] for r in relations] == [
        176301,
        200927,
        300001,
        300003,
        300005,
        300007,
        300009,
        300011,
    ]
    assert relations[0] == {
        "relation_type": "PREQUEL",
        "media_id": 176301,
        "title": "The Apothecary Diaries Season 2",
    }


async def test_the_airing_query_asks_the_studio_the_source_calls_main(anilist) -> None:
    """The studio is a fact the SOURCE states, so the query asks for its own main list.

    An unfiltered `studios { nodes }` is every production-committee member in an order
    AniList does not document, and taking the first animation studio out of it is a guess
    that happens to be right. `(isMain: true)` makes the answer the statement: what comes
    back is a main studio, so the name the payload prints is the source's own word. One
    selection only: a second, unfiltered list would be the same concept stated twice.
    """
    _, web = await fetch_art(anilist)
    query = " ".join(web.queries[-1].split())
    assert "studios(isMain: true)" in query
    assert query.count("studios") == 1


async def test_an_episode_states_the_main_studio_and_no_stand_in(anilist) -> None:
    """A stated maker travels; a producer is not a maker; nothing is invented."""
    items, _ = await fetch_art(anilist)
    assert items["episode:195516:12"]["payload"]["studio"] == "OLM"
    # 218532's only studio is a producer (`isAnimationStudio: false`): absent, not a label.
    assert "studio" not in items["episode:218532:3"]["payload"]


def test_a_coming_up_box_row_states_the_native_title_and_studio(anilist) -> None:
    """A box row is a card too: it states the show's own script and its maker.

    `Entry.titles` already reads `titles` off a row, so the box was the one part of the
    plugin whose rows could never state a native title. One `art_of` states both, so the
    writer and the reader cannot drift.
    """
    media = {
        "id": 195604,
        "isAdult": False,
        "episodes": 12,
        "siteUrl": "https://anilist.co/anime/195604",
        "title": {"english": "Black Clover Season 2", "native": "ブラッククローバー 第2期"},
        "studios": {"nodes": [{"id": 1, "name": "Studio Pierrot", "isAnimationStudio": True}]},
    }
    airing = anilist.airing_of({"media": media, "episode": 10, "airingAt": 1795266000})
    row = airing and anilist._next_row(airing)
    assert row is not None
    assert row["titles"]["native"] == "ブラッククローバー 第2期"
    assert row["studio"] == "Studio Pierrot"


async def test_studios_dedupe_by_id_not_name_and_keep_false_flags(anilist) -> None:
    items, _ = await fetch_art(anilist)
    studios = items["episode:195516:12"]["payload"]["studios"]
    ids = [s["id"] for s in studios]
    assert len(ids) == len(set(ids))  # id 28 was repeated in the raw nodes
    assert ids.count(28) == 1
    assert [s["name"] for s in studios if s["name"] == "OLM"] == ["OLM", "OLM"]
    assert {s["id"] for s in studios if s["name"] == "OLM"} == {28, 99999}
    assert next(s for s in studios if s["id"] == 28)["is_animation_studio"] is True
    assert items["episode:218532:3"]["payload"]["studios"] == [
        {"id": 245, "name": "Toho", "is_animation_studio": False}
    ]


async def test_missing_art_is_absent_not_empty(anilist) -> None:
    items, _ = await fetch_art(anilist)
    shorts = items["episode:218532:3"]["payload"]
    assert "banner" not in shorts
    assert shorts["titles"] == {
        "romaji": "Maomao no Hitorigoto 3rd Season",
        "native": "猫猫のひとりごと 第3期",
    }
    assert [(r["relation_type"], r["media_id"]) for r in shorts["relations"]] == [
        ("PREQUEL", 186148),
        ("PARENT", 195516),  # parent id is data; the renderer decides the fallback
    ]
    romaji = items["episode:188034:2"]["payload"]
    assert "relations" not in romaji  # zero relations, not an empty contradictory list
    assert romaji["titles"] == {"romaji": LONG_TITLE}
    assert len(romaji["titles"]["romaji"]) == 120
    assert "cover_color" not in romaji  # the source gave no hex colour
    assert romaji["banner"] == (
        "https://s4.anilist.co/file/anilistcdn/media/anime/banner/188034-lowres.jpg"
    )
