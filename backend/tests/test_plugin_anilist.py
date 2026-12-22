"""The `anilist` plugin (ADR-0045). No real network.

AniList is one GraphQL endpoint, so the fake answers by which query it was
sent: the user's list, the airing schedule, or trending.
"""

from __future__ import annotations

import hashlib
import json
from datetime import UTC, datetime, timedelta
from zoneinfo import ZoneInfo

import httpx2 as httpx
import pytest

from app.plugins.host import PluginHost
from app.plugins.sdk import TypedFailure
from app.services.ingest import HostContext
from tests.feeds import REPO_ROOT

NOW = datetime(2026, 11, 5, 12, 0, tzinfo=UTC)


def at(hours: float) -> int:
    return int((NOW + timedelta(hours=hours)).timestamp())


def media(media_id: int, title: str, *, adult: bool = False, episodes: int | None = 12) -> dict:
    return {
        "id": media_id,
        "isAdult": adult,
        "episodes": episodes,
        "siteUrl": f"https://anilist.co/anime/{media_id}",
        "title": {"english": title, "romaji": f"{title} (romaji)"},
        "coverImage": {"large": f"https://s4.anilist.co/cover/{media_id}.jpg"},
    }


WATCHING = {
    "MediaListCollection": {
        "lists": [
            {
                "entries": [
                    {"progress": 5, "media": {"id": 1, "isAdult": False}},
                    {"progress": 2, "media": {"id": 2, "isAdult": False}},
                    {"progress": 0, "media": {"id": 9, "isAdult": True}},
                ]
            }
        ]
    }
}

SCHEDULE = [
    {"episode": 5, "airingAt": at(-48), "media": media(1, "Frieren")},
    {"episode": 3, "airingAt": at(-3), "media": media(2, "Dandadan", episodes=None)},
    {"episode": 6, "airingAt": at(30), "media": media(1, "Frieren")},
    {"episode": 4, "airingAt": at(80), "media": media(2, "Dandadan", episodes=None)},
    {"episode": 1, "airingAt": at(-5), "media": media(9, "Adult show", adult=True)},
]


def trending(kind: str) -> list[dict]:
    first = media(100 if kind == "ANIME" else 200, f"Top {kind.lower()}")
    first["description"] = "<p>A story.<br><br>Second line.<br><br>(Source: WEBTOON)</p>"
    second = media(101 if kind == "ANIME" else 201, f"Next {kind.lower()}")
    second["description"] = None
    return [first, second, media(102, "Adult", adult=True)]


def ok(data: dict) -> httpx.Response:
    return httpx.Response(200, json={"data": data})


class FakeAniList:
    """Answers each GraphQL query by its kind; records what was asked."""

    def __init__(self, **overrides: httpx.Response) -> None:
        self.overrides = overrides
        self.asked: list[tuple[str, dict]] = []
        self.pages_left = 1
        self.now = NOW

    def handler(self, request: httpx.Request) -> httpx.Response:
        assert str(request.url) == "https://graphql.anilist.co"
        assert request.method == "POST"
        body = json.loads(request.content)
        query, variables = body["query"], body["variables"]
        kind = (
            "list"
            if "MediaListCollection" in query
            else "airing"
            if "airingSchedules" in query
            else "trending"
        )
        self.asked.append((kind, variables))
        if kind in self.overrides:
            return self.overrides[kind]
        if kind == "list":
            return ok(WATCHING)
        if kind == "airing":
            low, high = variables["from"], variables["to"]
            rows = [s for s in SCHEDULE if low < s["airingAt"] < high]
            self.pages_left -= 1
            return ok(
                {
                    "Page": {
                        "pageInfo": {"hasNextPage": self.pages_left > 0},
                        "airingSchedules": rows,
                    }
                }
            )
        return ok({"Page": {"media": trending(variables["type"])[: variables["perPage"]]}})

    def ctx(self) -> HostContext:
        transport = httpx.MockTransport(self.handler)
        return HostContext(http=httpx.AsyncClient(transport=transport), now=lambda: self.now)

    def kinds(self) -> list[str]:
        return [kind for kind, _ in self.asked]


@pytest.fixture(scope="module")
def anilist():
    loaded, skipped = PluginHost(REPO_ROOT / "plugins").discover()
    assert skipped == []
    return next(p for p in loaded if p.manifest.id == "anilist").module


def by_id(result) -> dict[str, dict]:
    assert isinstance(result, list), result
    return {item["external_id"]: item for item in result}


EPISODES_ONLY = {"username": "reader", "trending_anime": False}


DAY = "schedule:2026-11-05"


async def test_aired_episodes_are_items_and_coming_ones_one_box(anilist) -> None:
    web = FakeAniList()
    items = by_id(await anilist.fetch(web.ctx(), EPISODES_ONLY))
    assert sorted(items) == ["episode:1:5", "episode:2:3", DAY]

    aired = items["episode:1:5"]
    assert aired["type"] == "article"
    assert aired["title"] == "Frieren: Episode 5"
    assert aired["published_at"] == NOW - timedelta(hours=48)
    assert aired["url"] == "https://anilist.co/anime/1?episode=5"
    assert (
        aired["payload"]["summary"] == "Episode 5 of 12 aired Tue 03 Nov · 12:00. You're caught up."
    )
    assert aired["payload"]["image"] == {
        "url": "https://s4.anilist.co/cover/1.jpg",
        "alt": "Cover of Frieren",
    }
    behind = items["episode:2:3"]["payload"]["summary"]
    assert behind == "Episode 3 aired Thu 05 Nov · 09:00. You've watched 2."

    box = items[DAY]
    assert box["type"] == "article"
    assert box["title"] == "Coming up on your list"
    assert box["url"] == "https://anilist.co/user/reader/animelist?coming=2026-11-05"
    assert box["payload"]["body"] == [
        {
            "kind": "list",
            "ordered": False,
            "items": [
                "Fri 06 Nov · 18:00 — Frieren, episode 6 of 12",
                "Sun 08 Nov · 20:00 — Dandadan, episode 4",
            ],
        }
    ]
    assert box["payload"]["summary"] == (
        "2 episodes air in the next 7 days. Next: Frieren, episode 6, Fri 06 Nov · 18:00."
    )


async def test_an_aired_episode_carries_its_numbers(anilist) -> None:
    """The prose is for the page; the numbers are for the engine (ADR-0045
    amendment, ADR-0088 §6b). Progress is the reader's own count, so the paper
    can know it is one episode behind without reading a sentence."""
    web = FakeAniList()
    items = by_id(await anilist.fetch(web.ctx(), EPISODES_ONLY))

    behind = items["episode:2:3"]["payload"]
    assert behind["media_id"] == 2
    assert behind["episode"] == 3
    assert "of" not in behind  # AniList states no total for this show
    assert behind["watched"] == 2
    assert behind["aired_at"] == (NOW - timedelta(hours=3)).isoformat()

    caught_up = items["episode:1:5"]["payload"]
    assert caught_up["media_id"] == 1
    assert caught_up["episode"] == 5
    assert caught_up["of"] == 12
    assert caught_up["watched"] == 5
    assert caught_up["aired_at"] == (NOW - timedelta(hours=48)).isoformat()
    # The words the page already prints are unchanged by the numbers.
    assert caught_up["summary"] == ("Episode 5 of 12 aired Tue 03 Nov · 12:00. You're caught up.")


def test_an_episode_the_reader_has_not_started_states_zero(anilist) -> None:
    """Absent is not zero: `watched` is always stated on an episode item, so the
    engine never confuses "no progress known" with "not started"."""
    airing = anilist.airing_of(SCHEDULE[0])
    assert airing is not None
    item = anilist.episode_item(airing, 0, ZoneInfo("UTC"))
    assert item["payload"]["watched"] == 0
    assert "You've watched" not in item["payload"]["summary"]


async def test_the_schedule_box_states_what_is_next(anilist) -> None:
    """The alert ahead of an episode must be a number too: which show, which
    episode, and the instant it airs (ADR-0088 §6b, continuity)."""
    web = FakeAniList()
    box = by_id(await anilist.fetch(web.ctx(), EPISODES_ONLY))[DAY]
    rows = box["payload"]["next"]
    assert [(row["media_id"], row["episode"], row["airs_at"]) for row in rows] == [
        (1, 6, (NOW + timedelta(hours=30)).isoformat()),
        (2, 4, (NOW + timedelta(hours=80)).isoformat()),
    ]
    # Additive typed art on each row; the old keys above stay byte-equal.
    assert rows[0]["of"] == 12
    assert rows[0]["image"]["url"] == "https://s4.anilist.co/cover/1.jpg"
    assert box["payload"]["shape"] == "programme"


async def test_the_box_never_outranks_news_from_the_same_day(anilist) -> None:
    """The front page ranks newest first. An item timed by when an episode airs
    would lead the paper with next week's schedule (seen live), so the box is
    published at the start of the reader's day."""
    web = FakeAniList()
    box = by_id(await anilist.fetch(web.ctx(), EPISODES_ONLY))[DAY]
    assert box["published_at"] == datetime(2026, 11, 5, tzinfo=UTC)
    assert box["published_at"] <= NOW


async def test_each_day_has_its_own_box(anilist) -> None:
    """A daily paper prints today's schedule: a box already printed yesterday
    must not hide it (same id or same canonical address)."""
    today = by_id(await anilist.fetch(FakeAniList().ctx(), EPISODES_ONLY))
    tomorrow_web = FakeAniList()
    tomorrow_web.now = NOW + timedelta(days=1)
    tomorrow = by_id(await anilist.fetch(tomorrow_web.ctx(), EPISODES_ONLY))
    assert DAY in today and "schedule:2026-11-06" in tomorrow
    assert today[DAY]["url"] != tomorrow["schedule:2026-11-06"]["url"]


async def test_one_episode_coming_reads_in_the_singular(anilist) -> None:
    web = FakeAniList()
    box = by_id(await anilist.fetch(web.ctx(), {**EPISODES_ONLY, "upcoming_days": 2}))[DAY]
    assert box["payload"]["summary"].startswith("1 episode airs in the next 2 days.")


async def test_every_episode_item_has_an_address_of_its_own(anilist) -> None:
    """The composer hides an item whose canonical URL already printed: a shared
    show page would hide next week's episode behind this week's."""
    from app.core.sources.canonical import canonical_url

    web = FakeAniList()
    items = await anilist.fetch(web.ctx(), {"username": "reader"})
    assert isinstance(items, list)
    addresses = [canonical_url(item["url"]) for item in items]
    assert len(set(addresses)) == len(addresses)
    assert all(item["payload"]["url"] == item["url"] for item in items)


async def test_the_list_and_the_window_are_what_is_asked_for(anilist) -> None:
    web = FakeAniList()
    await anilist.fetch(
        web.ctx(), {"username": "reader", "upcoming_days": 3, "trending_anime": False}
    )
    assert web.kinds() == ["list", "airing"]
    assert web.asked[0][1] == {"user": "reader"}
    airing = web.asked[1][1]
    assert airing["ids"] == [1, 2]  # the adult title on the list is never asked about
    assert airing["from"] == at(-7 * 24)
    assert airing["to"] == at(3 * 24)


async def test_times_print_on_the_readers_clock(anilist) -> None:
    web = FakeAniList()
    config = {**EPISODES_ONLY, "timezone": "America/New_York"}
    items = by_id(await anilist.fetch(web.ctx(), config))
    box = items[DAY]  # 12:00 UTC is still the 5th in New York
    assert box["payload"]["body"][0]["items"][0] == "Fri 06 Nov · 13:00 — Frieren, episode 6 of 12"
    assert box["published_at"] == datetime(2026, 11, 5, 5, 0, tzinfo=UTC)  # NY midnight


async def test_upcoming_off_keeps_only_aired_episodes(anilist) -> None:
    web = FakeAniList()
    items = by_id(await anilist.fetch(web.ctx(), {**EPISODES_ONLY, "upcoming_days": 0}))
    assert sorted(items) == ["episode:1:5", "episode:2:3"]
    assert web.asked[1][1]["to"] == at(0)


async def test_new_episodes_off_keeps_only_coming_ones(anilist) -> None:
    web = FakeAniList()
    items = by_id(await anilist.fetch(web.ctx(), {**EPISODES_ONLY, "new_episodes": False}))
    assert sorted(items) == [DAY]
    assert web.asked[1][1]["from"] == at(0)


async def test_trending_only_never_reads_the_users_list(anilist) -> None:
    web = FakeAniList()
    config = {
        "username": "reader",
        "new_episodes": False,
        "upcoming_days": 0,
        "trending_manga": True,
        "trending_limit": 2,
    }
    items = by_id(await anilist.fetch(web.ctx(), config))
    assert web.kinds() == ["trending", "trending"]
    assert [v["type"] for _, v in web.asked] == ["ANIME", "MANGA"]
    assert sorted(items) == [
        "trending:anime:100",
        "trending:anime:101",
        "trending:manga:200",
        "trending:manga:201",
    ]
    top = items["trending:anime:100"]
    assert top["type"] == "article"
    assert top["published_at"] is None
    assert top["payload"]["body"] == [
        {"kind": "paragraph", "text": "A story."},
        {"kind": "paragraph", "text": "Second line."},
    ]  # the "(Source: ...)" credit is dropped
    assert top["payload"]["summary"] == "A story."
    assert "body" not in items["trending:anime:101"]["payload"]
    assert items["trending:anime:101"]["payload"]["summary"] == "Trending anime on AniList."


async def test_everything_off_sends_no_request(anilist) -> None:
    web = FakeAniList()
    config = {
        "username": "reader",
        "new_episodes": False,
        "upcoming_days": 0,
        "trending_anime": False,
    }
    assert await anilist.fetch(web.ctx(), config) == []
    assert web.asked == []


async def test_adult_titles_never_print(anilist) -> None:
    web = FakeAniList()
    items = await anilist.fetch(web.ctx(), {"username": "reader", "trending_limit": 3})
    assert isinstance(items, list)
    assert all("Adult" not in item["title"] for item in items)


async def test_a_trending_item_states_its_fetch_order_as_a_ranking(anilist) -> None:
    """Re-pinned by Facts-keep (23 November 2026): ADR-0097 §8 and owner decision 22
    supersede the earlier "no moving value" rule. The fetch order is the only order
    AniList states, so it is kept as `ordinal`/`of`; a moved ordinal versions the title
    on the next fetch, which is the stated cost of keeping a stated fact."""
    web = FakeAniList()
    first = by_id(await anilist.fetch(web.ctx(), {"username": "reader", "trending_limit": 2}))
    again = by_id(
        await anilist.fetch(FakeAniList().ctx(), {"username": "reader", "trending_limit": 2})
    )
    assert first == again  # this fixture returns the same order twice
    payload = first["trending:anime:100"]["payload"]
    assert set(payload) == {
        "title",
        "url",
        "summary",
        "body",
        "image",
        "shape",
        "source_name",
        "ordinal",
        "of",
        # S1: the source's own script travels on every card, so a spine can set it.
        "titles",
    }
    assert (payload["shape"], payload["ordinal"], payload["of"]) == ("ranking", 1, 2)


async def test_schedules_are_paged_at_most_four_times(anilist) -> None:
    web = FakeAniList()
    web.pages_left = 100  # AniList keeps saying there is another page
    await anilist.fetch(web.ctx(), EPISODES_ONLY)
    pages = [v["page"] for kind, v in web.asked if kind == "airing"]
    assert pages == [1, 2, 3, 4]


async def test_an_empty_watching_list_asks_for_no_schedule(anilist) -> None:
    empty = ok({"MediaListCollection": {"lists": []}})
    web = FakeAniList(list=empty)
    assert await anilist.fetch(web.ctx(), EPISODES_ONLY) == []
    assert web.kinds() == ["list"]


def graphql_error(status: int, message: str) -> httpx.Response:
    return httpx.Response(
        status, json={"errors": [{"message": message, "status": status}], "data": None}
    )


@pytest.mark.parametrize(
    ("answer", "kind", "detail"),
    [
        (graphql_error(404, "Private User"), "auth_required", "anilist profile is private"),
        (graphql_error(404, "Not Found."), "not_found", "anilist user not found"),
        (
            httpx.Response(429, json={"errors": [{"message": "Too Many Requests."}]}),
            "rate_limited",
            "http 429",
        ),
        (httpx.Response(500, content=b"<html>down</html>"), "unreachable", "http 500"),
        (httpx.Response(200, content=b"not json"), "parse_error", "anilist answer has no data"),
        (
            ok({"MediaListCollection": {"lists": "nope"}}),
            "parse_error",
            "anilist list has an unexpected shape",
        ),
    ],
)
async def test_a_list_problem_fails_the_run(anilist, answer, kind, detail) -> None:
    web = FakeAniList(list=answer)
    result = await anilist.fetch(web.ctx(), {"username": "reader"})
    assert result == TypedFailure(kind, detail)
    assert web.kinds() == ["list"]  # trending is not asked once the list failed


async def test_a_failed_trending_query_keeps_the_episodes(anilist) -> None:
    web = FakeAniList(trending=httpx.Response(500))
    items = by_id(await anilist.fetch(web.ctx(), {"username": "reader"}))
    assert sorted(items) == ["episode:1:5", "episode:2:3", DAY]


async def test_trending_alone_failing_fails_the_run(anilist) -> None:
    web = FakeAniList(trending=httpx.Response(503))
    config = {"username": "reader", "new_episodes": False, "upcoming_days": 0}
    assert await anilist.fetch(web.ctx(), config) == TypedFailure("unreachable", "http 503")


@pytest.mark.parametrize(
    ("config", "detail"),
    [
        ({}, "config.username is missing or not a username"),
        ({"username": "Has Space"}, "config.username is missing or not a username"),
        ({"username": "reader", "upcoming_days": 15}, "config.upcoming_days is out of range"),
        ({"username": "reader", "upcoming_days": True}, "config.upcoming_days is out of range"),
        ({"username": "reader", "trending_limit": 0}, "config.trending_limit is out of range"),
        ({"username": "reader", "new_episodes": "yes"}, "config.new_episodes is not true or false"),
        ({"username": "reader", "timezone": "Mars/Base"}, "config.timezone is not an IANA zone"),
    ],
)
async def test_a_wrong_config_is_a_typed_failure_without_a_request(anilist, config, detail) -> None:
    web = FakeAniList()
    assert await anilist.fetch(web.ctx(), config) == TypedFailure("schema_violation", detail)
    assert web.asked == []


def test_manifest_and_schema(anilist) -> None:
    loaded, _ = PluginHost(REPO_ROOT / "plugins").discover()
    plugin = next(p for p in loaded if p.manifest.id == "anilist")
    assert plugin.manifest.produces == ("article@1",)
    assert plugin.manifest.data_class == "public"
    schema = json.loads((REPO_ROOT / "plugins/anilist/config.schema.json").read_text("utf-8"))
    assert schema["required"] == ["username"]
    assert schema["properties"]["username"]["readOnly"] is True
    # The schema's defaults are the plugin's: an unset key means the same thing.
    defaults = {k: v["default"] for k, v in schema["properties"].items() if "default" in v}
    assert defaults == anilist.DEFAULTS


# --- One recorded response: new typed keys, identical old prose -----------------
#
# Provenance: backend/tests/fixtures/plugins/anilist/recorded-2026-11-28.json.
# Three public GraphQL reads at 2026-11-28T19:45:28Z, SHA-256 25bc87ea…. No key,
# no secrets, and no network when these tests run. The digests below were computed
# from the unmodified HEAD plugin by harness-local/.../baseline_prose.py.

RECORDED = REPO_ROOT / "backend/tests/fixtures/plugins/anilist/recorded-2026-11-28.json"
RECORDED_DOCUMENT = json.loads(RECORDED.read_text("utf-8"))
RECORDED_NOW = datetime.fromisoformat(RECORDED_DOCUMENT["provenance"]["fetched_at"])
RECORDED_CONFIG = {"username": "itsac3d", "trending_limit": 2}

PROSE_DIGESTS = {
    "episode:195516:9": "a1d30206caee86031371fc33d1cb3f0c1d741eff008ee7603d77e2ec4659380f",
    "episode:195604:9": "b490e37aac061b8757608656f34a2b1276e5cd4d2f3206650bfae365ce49bb3e",
    "schedule:2026-11-28": "c94320cc228d2a1ba7383d25e434cb76cddfd98b64684225831b894651b145ad",
    "trending:anime:195604": "3edd7f7f62cc9d810e6cd072f7dd37e8bbcbc091ce1ede07d8387e75b0ef52cc",
    "trending:anime:202250": "ced585e7786820c88409b6379bd7b09f6c49c51f120ac3477bedc022395e9ca8",
}
PROSE_KEYS = ("title", "url", "summary", "body", "published_at", "image")


class RecordedAniList:
    """The one fixture, served to the plugin with no live network."""

    def __init__(self, answers: dict | None = None) -> None:
        self.answers = answers if answers is not None else RECORDED_DOCUMENT["answers"]

    def handler(self, request: httpx.Request) -> httpx.Response:
        sent = json.loads(request.content)
        query, variables = sent["query"], sent["variables"]
        kind = (
            "list"
            if "MediaListCollection" in query
            else "airing"
            if "airingSchedules" in query
            else "trending"
        )
        data = self.answers[kind]["data"]
        if kind == "airing" and int(variables.get("page") or 1) > 1:
            data = {"Page": {"pageInfo": {"hasNextPage": False}, "airingSchedules": []}}
        return httpx.Response(200, json={"data": data})

    def ctx(self) -> HostContext:
        transport = httpx.MockTransport(self.handler)
        return HostContext(http=httpx.AsyncClient(transport=transport), now=lambda: RECORDED_NOW)


def prose_digest(item: dict) -> str:
    stated = {key: item["payload"].get(key) for key in PROSE_KEYS}
    return hashlib.sha256(
        json.dumps(stated, sort_keys=True, ensure_ascii=False).encode("utf-8")
    ).hexdigest()


async def test_recorded_airs_at_round_trips_to_anilists_epoch(anilist) -> None:
    items = by_id(await anilist.fetch(RecordedAniList().ctx(), RECORDED_CONFIG))
    rows = RECORDED_DOCUMENT["answers"]["airing"]["data"]["Page"]["airingSchedules"]
    epochs = {(row["media"]["id"], row["episode"]): row["airingAt"] for row in rows}

    aired = next(item for ext, item in items.items() if ext.startswith("episode:"))
    key = (aired["payload"]["media_id"], aired["payload"]["episode"])
    assert datetime.fromisoformat(aired["payload"]["airs_at"]).timestamp() == epochs[key]

    box = items["schedule:2026-11-28"]
    assert box["payload"]["shape"] == "programme"
    for row in box["payload"]["next"]:
        assert (
            datetime.fromisoformat(row["airs_at"]).timestamp()
            == epochs[(row["media_id"], row["episode"])]
        )

    trending = next(item for ext, item in items.items() if ext.startswith("trending:"))
    media_id = int(trending["external_id"].rsplit(":", 1)[-1])
    stated = next(
        media
        for media in RECORDED_DOCUMENT["answers"]["trending"]["data"]["Page"]["media"]
        if media["id"] == media_id
    )
    assert (
        datetime.fromisoformat(trending["payload"]["airs_at"]).timestamp()
        == stated["nextAiringEpisode"]["airingAt"]
    )


async def test_recorded_art_keys_are_additive_and_honest(anilist) -> None:
    items = by_id(await anilist.fetch(RecordedAniList().ctx(), RECORDED_CONFIG))
    aired = next(item for ext, item in items.items() if ext.startswith("episode:"))
    row = next(
        row
        for row in RECORDED_DOCUMENT["answers"]["airing"]["data"]["Page"]["airingSchedules"]
        if row["media"]["id"] == aired["payload"]["media_id"]
    )
    media = row["media"]
    payload = aired["payload"]
    assert payload["image"]["url"] == media["coverImage"]["large"]
    assert payload["image_extra_large"]["url"] == media["coverImage"]["extraLarge"]
    assert payload["banner_image"]["url"] == media["bannerImage"]
    assert payload["color"] == media["coverImage"]["color"]
    assert payload["studio"] == media["studios"]["nodes"][0]["name"]
    assert payload["season"] == media["season"]
    assert payload["season_year"] == media["seasonYear"]

    empty = json.loads(json.dumps(RECORDED_DOCUMENT["answers"]))
    for row in empty["airing"]["data"]["Page"]["airingSchedules"]:
        row["media"]["coverImage"]["extraLarge"] = None
        row["media"]["bannerImage"] = None
        row["media"]["coverImage"]["color"] = None
        row["media"]["studios"]["nodes"] = []
    missing = by_id(await anilist.fetch(RecordedAniList(empty).ctx(), RECORDED_CONFIG))
    aired_without = next(item for ext, item in missing.items() if ext.startswith("episode:"))
    for key in ("image_extra_large", "banner_image", "color", "studio"):
        assert key not in aired_without["payload"]


async def test_recorded_prose_is_byte_identical_to_head(anilist) -> None:
    items = await anilist.fetch(RecordedAniList().ctx(), RECORDED_CONFIG)
    assert {item["external_id"]: prose_digest(item) for item in items} == PROSE_DIGESTS
