"""The `spotify` plugin (ADR-0118). No real network.

The fake answers Spotify's Web API the way the documentation describes, and
records what was asked: the path, the query and the bearer token.
"""

from __future__ import annotations

import asyncio
import json
from datetime import UTC, datetime

import httpx2 as httpx
import pytest

from app.plugins.host import PluginHost
from app.plugins.sdk import TypedFailure
from app.services.ingest import HostContext
from tests.feeds import REPO_ROOT

NOW = datetime(2026, 11, 10, 12, 0, tzinfo=UTC)
TOKEN = "access-token-for-ada"

CONFIG = {"access_token": TOKEN, "connection_id": "00000000-0000-0000-0000-000000000001"}


def spotify_url(kind: str, ident: str) -> dict:
    return {"spotify": f"https://open.spotify.com/{kind}/{ident}"}


def artist(n: int, name: str | None = None) -> dict:
    return {"id": f"artist{n}", "name": name or f"Artist {n}"}


def album(n: int, name: str, released: str, *, kind: str = "album", tracks: int = 10) -> dict:
    return {
        "id": f"album{n}",
        "name": name,
        "album_type": kind,
        "release_date": released,
        "total_tracks": tracks,
        "external_urls": spotify_url("album", f"album{n}"),
        "images": [{"url": f"https://i.scdn.co/image/album{n}", "width": 640}],
    }


def episode(n: int, name: str, released: str, description: str = "") -> dict:
    return {
        "id": f"ep{n}",
        "name": name,
        "release_date": released,
        "description": description,
        "external_urls": spotify_url("episode", f"ep{n}"),
        "images": [{"url": f"https://i.scdn.co/image/ep{n}", "width": 640}],
    }


def show(n: int, name: str) -> dict:
    return {
        "id": f"show{n}",
        "name": name,
        "external_urls": spotify_url("show", f"show{n}"),
        "images": [{"url": f"https://i.scdn.co/image/show{n}", "width": 640}],
    }


class FakeApi:
    """Spotify's Web API for one signed-in account, with parameters to misbehave."""

    def __init__(self) -> None:
        self.artists = [artist(1), artist(2)]
        self.albums: dict[str, list[dict]] = {
            "artist1": [
                album(1, "Fresh", "2026-11-07"),
                album(2, "Old", "2026-01-01"),
                album(3, "Brand New EP", "2026-11-09", kind="single", tracks=1),
            ],
            "artist2": [album(4, "Collab", "2026-11-08")],
        }
        self.shows = [show(1, "The Pod")]
        self.episodes: dict[str, list[dict]] = {
            "show1": [
                episode(1, "Latest", "2026-11-09", "First line.\nSecond line."),
                episode(2, "Ancient", "2026-06-01"),
            ]
        }
        self.fail: dict[str, httpx.Response] = {}
        self.asked: list[tuple[str, dict[str, str]]] = []
        self.tokens: set[str] = set()
        self.refusals: list[str] = []  # 401s from the provider gate, before this fake is called
        self.running = 0
        self.peak = 0
        self.page_size = 50

    def handler(self, request: httpx.Request) -> httpx.Response:
        assert request.url.host == "api.spotify.com"
        assert request.method == "GET"
        path = request.url.path.removeprefix("/v1")
        query = dict(request.url.params)
        self.asked.append((path, query))
        self.tokens.add(request.headers.get("authorization", ""))
        for prefix, response in self.fail.items():
            if path.startswith(prefix):
                return response
        if path == "/me/following":
            return self._following(query)
        if path.startswith("/artists/") and path.endswith("/albums"):
            artist_id = path.split("/")[2]
            return httpx.Response(200, json={"items": self.albums.get(artist_id, [])})
        if path == "/me/shows":
            return httpx.Response(200, json={"items": [{"show": s} for s in self.shows]})
        if path.startswith("/shows/") and path.endswith("/episodes"):
            show_id = path.split("/")[2]
            return httpx.Response(200, json={"items": self.episodes.get(show_id, [])})
        return httpx.Response(404)

    def _following(self, query: dict[str, str]) -> httpx.Response:
        assert query["type"] == "artist"
        start = int(query.get("after", "0"))
        page = self.artists[start : start + self.page_size]
        end = start + len(page)
        cursors = {"after": str(end)} if end < len(self.artists) else {"after": None}
        return httpx.Response(200, json={"artists": {"items": page, "cursors": cursors}})

    def record_refusal(self, request: httpx.Request) -> None:
        """A provider gate refused a token before the plugin's fake API saw it."""
        self.refusals.append(request.url.path.removeprefix("/v1"))

    def ctx(self) -> HostContext:
        transport = httpx.MockTransport(self.handler)
        return HostContext(http=httpx.AsyncClient(transport=transport), now=lambda: NOW)

    def paths(self) -> list[str]:
        return [path for path, _ in self.asked]


@pytest.fixture(scope="module")
def spotify():
    loaded, skipped = PluginHost(REPO_ROOT / "plugins").discover()
    assert skipped == []
    return next(p for p in loaded if p.manifest.id == "spotify")


def by_id(result) -> dict[str, dict]:
    assert isinstance(result, list), result
    return {item["external_id"]: item for item in result}


# --- the manifest -----------------------------------------------------------------


def test_the_plugin_declares_that_it_signs_in_with_spotify(spotify) -> None:
    assert spotify.manifest.auth_provider == "spotify"
    assert spotify.manifest.data_class == "personal"
    assert spotify.manifest.produces == ("article@1",)
    schema = spotify.manifest.config_schema
    assert schema["required"] == ["connection_id"]
    assert schema["properties"]["connection_id"]["readOnly"] is True


# --- new releases -----------------------------------------------------------------


async def test_new_releases_are_items_and_old_ones_are_not(spotify) -> None:
    api = FakeApi()
    items = by_id(await spotify.module.fetch(api.ctx(), {**CONFIG, "new_episodes": False}))
    assert set(items) == {"release:album1", "release:album3", "release:album4"}

    fresh = items["release:album1"]
    assert fresh["type"] == "article" and fresh["schema_version"] == 1
    assert fresh["title"] == "New from Artist 1: Fresh"
    assert fresh["url"] == "https://open.spotify.com/album/album1"
    assert fresh["published_at"] == datetime(2026, 11, 7, tzinfo=UTC)
    assert fresh["payload"]["image"] == {
        "url": "https://i.scdn.co/image/album1",
        "alt": "Cover of Fresh",
    }
    assert "Album by Artist 1 (10 tracks)" in fresh["payload"]["summary"]
    assert "Single by Artist 1" in items["release:album3"]["payload"]["summary"]


async def test_release_window_is_a_setting(spotify) -> None:
    api = FakeApi()
    config = {**CONFIG, "new_episodes": False, "release_days": 1}
    items = by_id(await spotify.module.fetch(api.ctx(), config))
    assert set(items) == {"release:album3"}  # 9 November; the others are 2 and 3 days older
    config["release_days"] = 2
    items = by_id(await spotify.module.fetch(api.ctx(), config))
    assert set(items) == {"release:album3", "release:album4"}


async def test_a_release_credited_to_two_followed_artists_is_one_item(spotify) -> None:
    api = FakeApi()
    api.albums["artist2"] = [album(1, "Fresh", "2026-11-07")]  # the same album id
    result = await spotify.module.fetch(api.ctx(), {**CONFIG, "new_episodes": False})
    assert [i["external_id"] for i in result].count("release:album1") == 1


async def test_only_that_many_artists_are_checked(spotify) -> None:
    api = FakeApi()
    api.artists = [artist(n) for n in range(1, 11)]
    await spotify.module.fetch(api.ctx(), {**CONFIG, "new_episodes": False, "max_artists": 3})
    asked = [p for p in api.paths() if p.endswith("/albums")]
    assert len(asked) == 3


async def test_followed_artists_are_read_a_page_at_a_time_up_to_the_cap(spotify) -> None:
    api = FakeApi()
    api.page_size = 3
    api.artists = [artist(n) for n in range(1, 31)]
    await spotify.module.fetch(api.ctx(), {**CONFIG, "new_episodes": False, "max_artists": 5})
    pages = [q for p, q in api.asked if p == "/me/following"]
    assert pages[0].get("after") is None and pages[1]["after"] == "3"
    assert len([p for p in api.paths() if p.endswith("/albums")]) == 5


async def test_the_artist_list_is_never_read_more_than_two_pages_deep(spotify) -> None:
    api = FakeApi()
    api.page_size = 1
    api.artists = [artist(n) for n in range(1, 40)]
    await spotify.module.fetch(api.ctx(), {**CONFIG, "new_episodes": False})
    assert len([p for p in api.paths() if p == "/me/following"]) == 2


# --- new episodes -----------------------------------------------------------------


async def test_new_episodes_of_saved_shows_are_items(spotify) -> None:
    api = FakeApi()
    items = by_id(await spotify.module.fetch(api.ctx(), {**CONFIG, "new_releases": False}))
    assert set(items) == {"episode:ep1"}
    item = items["episode:ep1"]
    assert item["title"] == "The Pod: Latest"
    assert item["url"] == "https://open.spotify.com/episode/ep1"
    assert item["payload"]["summary"] == "First line.\nSecond line."
    assert item["payload"]["body"] == [
        {"kind": "paragraph", "text": "First line."},
        {"kind": "paragraph", "text": "Second line."},
    ]
    assert item["payload"]["image"]["url"] == "https://i.scdn.co/image/ep1"
    assert ("/shows/show1/episodes", {"limit": "5", "market": "from_token"}) in api.asked


async def test_an_episode_without_its_own_cover_uses_the_shows(spotify) -> None:
    api = FakeApi()
    api.episodes["show1"] = [{**episode(1, "Latest", "2026-11-09"), "images": []}]
    items = by_id(await spotify.module.fetch(api.ctx(), {**CONFIG, "new_releases": False}))
    assert items["episode:ep1"]["payload"]["image"]["url"] == "https://i.scdn.co/image/show1"


# --- which parts are asked for ----------------------------------------------------


async def test_turned_off_parts_send_no_request(spotify) -> None:
    api = FakeApi()
    result = await spotify.module.fetch(
        api.ctx(), {**CONFIG, "new_releases": False, "new_episodes": False}
    )
    assert result == [] and api.asked == []


async def test_releases_only_never_reads_saved_shows(spotify) -> None:
    api = FakeApi()
    await spotify.module.fetch(api.ctx(), {**CONFIG, "new_episodes": False})
    assert "/me/shows" not in api.paths()


async def test_both_parts_are_on_by_default(spotify) -> None:
    api = FakeApi()
    items = by_id(await spotify.module.fetch(api.ctx(), dict(CONFIG)))
    assert "release:album1" in items and "episode:ep1" in items


# --- the token --------------------------------------------------------------------


async def test_every_request_carries_the_token_and_no_item_does(spotify) -> None:
    api = FakeApi()
    result = await spotify.module.fetch(api.ctx(), dict(CONFIG))
    assert api.tokens == {f"Bearer {TOKEN}"}
    assert TOKEN not in json.dumps(result, default=str)


@pytest.mark.parametrize("config", [{}, {"access_token": ""}, {"access_token": 5}])
async def test_no_token_is_auth_required_and_asks_nothing(spotify, config) -> None:
    api = FakeApi()
    result = await spotify.module.fetch(api.ctx(), config)
    assert isinstance(result, TypedFailure) and result.kind == "auth_required"
    assert api.asked == []


# --- failures ---------------------------------------------------------------------


@pytest.mark.parametrize(
    ("status", "kind"),
    [(401, "auth_required"), (403, "auth_required"), (429, "rate_limited"), (500, "unreachable")],
)
async def test_a_refusal_reading_the_followed_artists_fails_the_run(
    spotify, status: int, kind: str
) -> None:
    api = FakeApi()
    api.fail["/me/following"] = httpx.Response(status, headers={"retry-after": "7"})
    result = await spotify.module.fetch(api.ctx(), {**CONFIG, "new_episodes": False})
    assert isinstance(result, TypedFailure) and result.kind == kind
    if status == 429:
        assert "7" in result.detail


async def test_a_401_detail_names_a_refused_token_and_a_403_does_not(spotify) -> None:
    api = FakeApi()
    api.fail["/me/following"] = httpx.Response(401)
    refused = await spotify.module.fetch(api.ctx(), {**CONFIG, "new_episodes": False})
    assert isinstance(refused, TypedFailure)
    assert (refused.kind, refused.detail) == ("auth_required", "http 401: token refused")

    api = FakeApi()
    api.fail["/me/following"] = httpx.Response(403)
    allowlist = await spotify.module.fetch(api.ctx(), {**CONFIG, "new_episodes": False})
    assert isinstance(allowlist, TypedFailure)
    assert allowlist.kind == "auth_required"
    assert allowlist.detail != refused.detail


async def test_a_refusal_reading_saved_shows_fails_the_run(spotify) -> None:
    api = FakeApi()
    api.fail["/me/shows"] = httpx.Response(401)
    result = await spotify.module.fetch(api.ctx(), {**CONFIG, "new_releases": False})
    assert isinstance(result, TypedFailure) and result.kind == "auth_required"


async def test_one_artist_that_cannot_be_read_leaves_the_rest(spotify) -> None:
    api = FakeApi()
    api.fail["/artists/artist1/albums"] = httpx.Response(500)
    items = by_id(await spotify.module.fetch(api.ctx(), {**CONFIG, "new_episodes": False}))
    assert set(items) == {"release:album4"}


async def test_every_artist_failing_is_a_failure_not_an_empty_paper(spotify) -> None:
    api = FakeApi()
    api.fail["/artists/"] = httpx.Response(429)
    result = await spotify.module.fetch(api.ctx(), {**CONFIG, "new_episodes": False})
    assert isinstance(result, TypedFailure) and result.kind == "rate_limited"


async def test_a_failed_part_keeps_the_other_parts_items(spotify) -> None:
    api = FakeApi()
    api.fail["/shows/"] = httpx.Response(500)
    items = by_id(await spotify.module.fetch(api.ctx(), dict(CONFIG)))
    assert "release:album1" in items and not any(k.startswith("episode:") for k in items)


async def test_an_answer_that_is_not_json_is_a_parse_error(spotify) -> None:
    api = FakeApi()
    api.fail["/me/following"] = httpx.Response(200, content=b"<html>")
    result = await spotify.module.fetch(api.ctx(), {**CONFIG, "new_episodes": False})
    assert isinstance(result, TypedFailure) and result.kind == "parse_error"


# --- guards on what Spotify sends -------------------------------------------------


async def test_an_item_that_does_not_link_back_to_spotify_is_dropped(spotify) -> None:
    api = FakeApi()
    api.albums["artist1"] = [
        {**album(1, "Fresh", "2026-11-07"), "external_urls": {"spotify": "https://evil.test/x"}},
        {**album(5, "No link", "2026-11-07"), "external_urls": {}},
    ]
    api.albums["artist2"] = []
    result = await spotify.module.fetch(api.ctx(), {**CONFIG, "new_episodes": False})
    assert result == []


async def test_a_cover_that_is_not_https_is_left_out(spotify) -> None:
    api = FakeApi()
    api.albums["artist1"] = [{**album(1, "Fresh", "2026-11-07"), "images": [{"url": "http://x"}]}]
    items = by_id(await spotify.module.fetch(api.ctx(), {**CONFIG, "new_episodes": False}))
    assert "image" not in items["release:album1"]["payload"]


@pytest.mark.parametrize("released", ["2026-11", "2026"])
async def test_a_release_dated_only_to_the_month_or_year_is_read_as_its_first_day(
    spotify, released: str
) -> None:
    api = FakeApi()
    api.albums["artist1"] = [album(1, "Vague", released)]
    api.albums["artist2"] = []
    result = await spotify.module.fetch(
        api.ctx(), {**CONFIG, "new_episodes": False, "release_days": 30}
    )
    expected = datetime(2026, 11 if released == "2026-11" else 1, 1, tzinfo=UTC)
    in_window = expected.date() >= datetime(2026, 10, 11).date()
    assert [i["published_at"] for i in result] == ([expected] if in_window else [])


@pytest.mark.parametrize("bad", ["", "soon", "2026-13-40", None])
async def test_an_unreadable_release_date_drops_the_item(spotify, bad) -> None:
    api = FakeApi()
    api.albums["artist1"] = [album(1, "Odd", "2026-11-07") | {"release_date": bad}]
    api.albums["artist2"] = []
    assert await spotify.module.fetch(api.ctx(), {**CONFIG, "new_episodes": False}) == []


# --- behaviour --------------------------------------------------------------------


async def test_at_most_four_requests_are_in_flight(spotify) -> None:
    api = FakeApi()
    api.artists = [artist(n) for n in range(1, 21)]
    state = {"now": 0, "peak": 0}

    async def slow(request: httpx.Request) -> httpx.Response:
        state["now"] += 1
        state["peak"] = max(state["peak"], state["now"])
        await asyncio.sleep(0.01)
        state["now"] -= 1
        return api.handler(request)

    ctx = HostContext(http=httpx.AsyncClient(transport=httpx.MockTransport(slow)), now=lambda: NOW)
    await spotify.module.fetch(ctx, {**CONFIG, "new_episodes": False})
    assert 1 < state["peak"] <= 4


async def test_the_same_account_gives_the_same_items_twice(spotify) -> None:
    first = await spotify.module.fetch(FakeApi().ctx(), dict(CONFIG))
    second = await spotify.module.fetch(FakeApi().ctx(), dict(CONFIG))
    assert first == second


@pytest.mark.parametrize(
    "setting",
    [{"release_days": 0}, {"release_days": 31}, {"max_artists": 101}, {"new_releases": 1}],
)
async def test_a_setting_out_of_range_is_a_schema_violation(spotify, setting) -> None:
    api = FakeApi()
    result = await spotify.module.fetch(api.ctx(), {**CONFIG, **setting})
    assert isinstance(result, TypedFailure) and result.kind == "schema_violation"
    assert api.asked == []
