"""Host-owned fetch runtime: shared robots/budget/pacing, no shared responses."""

from __future__ import annotations

import uuid
from datetime import UTC, datetime, timedelta
from typing import Any, cast

import httpx

from app.fetch import build_client
from app.fetch.policy import SAFE, effective_policy
from app.services.feed_discovery import discover_feeds, discover_feeds_for_user
from app.services.recipe_desk import inspect_page
from app.services.recipe_preview import preview_recipe

PUBLIC = "93.184.215.14"
ARTICLE_HTML = "<html><body><article><h2>One</h2><a href='/one'>Read</a></article></body></html>"


def _resolver(table: dict[str, list[str]] | None = None):
    hosts = table or {}

    async def resolve(host: str, port: int) -> list[str]:
        return hosts.get(host, [PUBLIC])

    return resolve


async def _no_destination_check(url: object, resolver: object) -> None:
    return None


def _mock_default_network(monkeypatch: Any, handler: Any) -> None:
    monkeypatch.setattr(
        "app.fetch.guard._pinned_transport",
        lambda resolver: httpx.MockTransport(handler),
    )
    monkeypatch.setattr("app.fetch.guard.check_destination", _no_destination_check)


async def test_fresh_host_clients_share_robots_across_preview_desk_and_discovery(
    monkeypatch: Any,
) -> None:
    origin = "https://shared-fetch.test"
    calls: list[tuple[str, str]] = []

    def handler(request: httpx.Request) -> httpx.Response:
        calls.append((request.url.host, request.url.path))
        if request.url.path == "/robots.txt":
            return httpx.Response(
                200,
                text=f"User-agent: *\nAllow: /\nSitemap: {origin}/sitemap.xml\n",
                request=request,
            )
        if request.url.path in ("/recipe", "/page"):
            return httpx.Response(
                200,
                text=ARTICLE_HTML,
                headers={"content-type": "text/html"},
                request=request,
            )
        if request.url.path == "/":
            return httpx.Response(
                200,
                text="<html><head><title>Home</title></head><body>No feeds</body></html>",
                headers={"content-type": "text/html"},
                request=request,
            )
        if request.url.path == "/sitemap.xml":
            return httpx.Response(
                200,
                content=(b"<urlset><url><loc>https://shared-fetch.test/story</loc></url></urlset>"),
                headers={"content-type": "application/xml"},
                request=request,
            )
        return httpx.Response(404, request=request)

    _mock_default_network(monkeypatch, handler)
    preview = await preview_recipe(
        {
            "url": f"{origin}/recipe",
            "items": "article",
            "fields": {
                "title": {"selector": "h2"},
                "url": {"selector": "a", "attr": "href"},
            },
        }
    )
    assert preview["item_count"] == 1
    desk = await inspect_page(url=f"{origin}/page", mode="http", user_id=uuid.uuid4())
    assert desk["status"] == 200

    async def fake_policy(session: Any, *, user_id: Any) -> Any:
        return effective_policy(SAFE)

    monkeypatch.setattr("app.services.feed_discovery.resolve_effective_policy", fake_policy)
    discovered = await discover_feeds_for_user(
        cast(Any, object()), user_id=uuid.uuid4(), url=f"{origin}/"
    )
    assert [candidate["url"] for candidate in discovered["candidates"]] == [f"{origin}/sitemap.xml"]
    assert discovered["candidates"][0]["discovered_by"] == "robots_sitemap"
    assert calls == [
        ("shared-fetch.test", "/robots.txt"),
        ("shared-fetch.test", "/recipe"),
        ("shared-fetch.test", "/page"),
        ("shared-fetch.test", "/"),
        ("shared-fetch.test", "/sitemap.xml"),
    ]


async def test_retry_after_defers_the_next_fresh_host_client(monkeypatch: Any) -> None:
    origin = "https://defer-fetch.test"
    calls: list[str] = []

    def handler(request: httpx.Request) -> httpx.Response:
        calls.append(request.url.path)
        if request.url.path == "/robots.txt":
            return httpx.Response(200, text="User-agent: *\nAllow: /\n", request=request)
        if request.url.path == "/a":
            return httpx.Response(200, text="ok", headers={"Retry-After": "30"}, request=request)
        return httpx.Response(200, text="unexpected", request=request)

    _mock_default_network(monkeypatch, handler)
    async with build_client() as first:
        first_response = await first.get(f"{origin}/a")
    assert first_response.status_code == 200
    async with build_client() as second:
        deferred = await second.get(f"{origin}/b")
    assert deferred.status_code == 429
    assert deferred.headers["X-Tea-Host-Budget"] == "deferred"
    assert int(deferred.headers["Retry-After"]) >= 1
    assert calls == ["/robots.txt", "/a"]


async def test_shared_runtime_keeps_robots_ttl_across_fresh_clients(monkeypatch: Any) -> None:
    from app.fetch.budget import HostBudget
    from app.fetch.client import FetchRuntime
    from app.fetch.pacing import OriginPacer
    from app.fetch.robots import RobotsCache

    clock = [1000.0]
    runtime = FetchRuntime(
        budget=HostBudget(),
        robots=RobotsCache(ttl_s=60.0, monotonic=lambda: clock[0]),
        pacer=OriginPacer(monotonic=lambda: clock[0]),
    )
    paths: list[str] = []

    def handler(request: httpx.Request) -> httpx.Response:
        paths.append(request.url.path)
        if request.url.path == "/robots.txt":
            return httpx.Response(200, text="User-agent: *\nAllow: /\n", request=request)
        return httpx.Response(200, text="ok", request=request)

    async def fetch(path: str) -> httpx.Response:
        async with build_client(
            inner=httpx.MockTransport(handler),
            resolver=_resolver(),
            runtime=runtime,
        ) as client:
            return await client.get(f"https://ttl-fetch.test{path}")

    assert (await fetch("/one")).status_code == 200
    assert (await fetch("/two")).status_code == 200
    assert paths == ["/robots.txt", "/one", "/two"]
    clock[0] += 61.0
    assert (await fetch("/three")).status_code == 200
    assert paths == ["/robots.txt", "/one", "/two", "/robots.txt", "/three"]


async def test_shared_runtime_returns_deferral_before_robots_and_does_not_cache_it(
    monkeypatch: Any,
) -> None:
    from app.fetch.budget import HostBudget
    from app.fetch.client import FetchRuntime

    clock = [datetime(2026, 12, 17, 12, 0, tzinfo=UTC)]
    runtime = FetchRuntime(budget=HostBudget(now=lambda: clock[0]))
    origin = "https://defer-robots.test"
    calls: list[str] = []

    def handler(request: httpx.Request) -> httpx.Response:
        calls.append(request.url.path)
        if request.url.path == "/robots.txt":
            return httpx.Response(200, text="User-agent: *\nAllow: /\n", request=request)
        if request.url.path == "/page":
            return httpx.Response(200, text="ok", headers={"Retry-After": "30"}, request=request)
        return httpx.Response(200, text="ok", request=request)

    async with build_client(
        inner=httpx.MockTransport(handler),
        resolver=_resolver(),
        runtime=runtime,
        mode="stealth",
    ) as stealth:
        assert (await stealth.get(f"{origin}/page")).status_code == 200
    async with build_client(
        inner=httpx.MockTransport(handler),
        resolver=_resolver(),
        runtime=runtime,
        mode=SAFE,
    ) as deferred_client:
        deferred = await deferred_client.get(f"{origin}/next")
    assert deferred.status_code == 429
    assert deferred.headers["X-Tea-Host-Budget"] == "deferred"
    assert calls == ["/page"]
    clock[0] += timedelta(seconds=31)
    async with build_client(
        inner=httpx.MockTransport(handler),
        resolver=_resolver(),
        runtime=runtime,
        mode=SAFE,
    ) as ready:
        ready_response = await ready.get(f"{origin}/next")
    assert ready_response.status_code == 200
    assert calls == ["/page", "/robots.txt", "/next"]


async def test_ingest_policy_rebuild_shares_the_host_runtime(monkeypatch: Any) -> None:
    from app.fetch.budget import HostBudget
    from app.fetch.client import FetchRuntime
    from app.services.ingest import _client_for_policy

    clock = [datetime(2026, 12, 17, 12, 0, tzinfo=UTC)]
    runtime = FetchRuntime(budget=HostBudget(now=lambda: clock[0]))
    calls: list[str] = []

    def handler(request: httpx.Request) -> httpx.Response:
        calls.append(request.url.path)
        if request.url.path == "/robots.txt":
            return httpx.Response(200, text="User-agent: *\nAllow: /\n", request=request)
        return httpx.Response(200, text="ok", headers={"Retry-After": "30"}, request=request)

    async with build_client(
        inner=httpx.MockTransport(handler),
        resolver=_resolver(),
        runtime=runtime,
        mode=SAFE,
    ) as safe:
        stealth, owns = _client_for_policy(safe, effective_policy(None))
        assert owns is True
        try:
            assert (await stealth.get("https://rebuild-fetch.test/page")).status_code == 200
        finally:
            await stealth.aclose()
        deferred = await safe.get("https://rebuild-fetch.test/next")
    assert deferred.status_code == 429
    assert deferred.headers["X-Tea-Host-Budget"] == "deferred"
    assert calls == ["/page"]


async def test_shared_runtime_does_not_share_responses_or_credentials(monkeypatch: Any) -> None:
    origin = "https://isolation-fetch.test"
    seen: list[str] = []
    robots = 0

    def handler(request: httpx.Request) -> httpx.Response:
        nonlocal robots
        if request.url.path == "/robots.txt":
            robots += 1
            return httpx.Response(200, text="User-agent: *\nAllow: /\n", request=request)
        authorization = request.headers.get("authorization", "")
        seen.append(authorization)
        return httpx.Response(200, text=f"body-for-{authorization}", request=request)

    _mock_default_network(monkeypatch, handler)
    async with build_client() as first:
        alpha = await first.get(f"{origin}/item", headers={"Authorization": "Bearer alpha"})
    async with build_client() as second:
        beta = await second.get(f"{origin}/item", headers={"Authorization": "Bearer beta"})
    assert alpha.text == "body-for-Bearer alpha"
    assert beta.text == "body-for-Bearer beta"
    assert robots == 1
    assert seen == ["Bearer alpha", "Bearer beta"]


async def test_cached_robots_refusal_precedes_host_deferral() -> None:
    from app.fetch.budget import HostBudget
    from app.fetch.client import FetchRuntime

    clock = [datetime(2026, 12, 17, 12, 0, tzinfo=UTC)]
    runtime = FetchRuntime(budget=HostBudget(now=lambda: clock[0]))
    origin = "https://refusal-defer.test"
    calls: list[str] = []

    def handler(request: httpx.Request) -> httpx.Response:
        calls.append(request.url.path)
        if request.url.path == "/robots.txt":
            return httpx.Response(200, text="User-agent: *\nDisallow: /private\n", request=request)
        if request.url.path == "/public":
            return httpx.Response(200, text="ok", headers={"Retry-After": "30"}, request=request)
        raise AssertionError("a refused or deferred target was reached")

    async with build_client(
        inner=httpx.MockTransport(handler),
        resolver=_resolver(),
        runtime=runtime,
        mode=SAFE,
    ) as first:
        assert (await first.get(f"{origin}/public")).status_code == 200
    async with build_client(
        inner=httpx.MockTransport(handler),
        resolver=_resolver(),
        runtime=runtime,
        mode=SAFE,
    ) as refused:
        denied = await refused.get(f"{origin}/private")
    assert denied.status_code == 403
    assert denied.headers["X-Tea-Fetch-Policy"] == "robots-disallowed"
    async with build_client(
        inner=httpx.MockTransport(handler),
        resolver=_resolver(),
        runtime=runtime,
        mode=SAFE,
    ) as deferred_client:
        deferred = await deferred_client.get(f"{origin}/other")
    assert deferred.status_code == 429
    assert deferred.headers["X-Tea-Host-Budget"] == "deferred"
    assert calls == ["/robots.txt", "/public"]


async def test_deferral_during_safe_discovery_does_not_poison_robots_cache() -> None:
    from app.fetch.budget import HostBudget
    from app.fetch.client import FetchRuntime
    from app.fetch.robots import robots_rules

    clock = [datetime(2026, 12, 17, 12, 0, tzinfo=UTC)]
    runtime = FetchRuntime(budget=HostBudget(now=lambda: clock[0]))
    origin = "https://defer-discovery.test"
    calls: list[str] = []

    def handler(request: httpx.Request) -> httpx.Response:
        calls.append(request.url.path)
        if request.url.path == "/robots.txt":
            return httpx.Response(
                200,
                text=f"User-agent: *\nAllow: /\nSitemap: {origin}/sitemap.xml\n",
                request=request,
            )
        if request.url.path == "/page":
            return httpx.Response(200, text="ok", headers={"Retry-After": "30"}, request=request)
        if request.url.path == "/":
            return httpx.Response(
                200,
                text="<html><head><title>Home</title></head><body>No feeds</body></html>",
                headers={"content-type": "text/html"},
                request=request,
            )
        if request.url.path == "/sitemap.xml":
            return httpx.Response(
                200,
                content=b"<urlset><url><loc>https://defer-discovery.test/a</loc></url></urlset>",
                headers={"content-type": "application/xml"},
                request=request,
            )
        if request.url.path == "/other":
            return httpx.Response(200, text="ok", request=request)
        return httpx.Response(404, request=request)

    async with build_client(
        inner=httpx.MockTransport(handler),
        resolver=_resolver(),
        runtime=runtime,
        mode="stealth",
    ) as stealth:
        assert (await stealth.get(f"{origin}/page")).status_code == 200
    async with build_client(
        inner=httpx.MockTransport(handler),
        resolver=_resolver(),
        runtime=runtime,
        mode=SAFE,
    ) as safe:
        result = await discover_feeds(safe, url=f"{origin}/", mode=SAFE)
        assert result["candidates"] == []
        assert runtime.robots.peek(origin) is None
        rules = await robots_rules(safe, origin)
        assert not rules.deny_all and rules.sitemaps == ()
        assert runtime.robots.peek(origin) is None
        assert calls == ["/page"]
        clock[0] += timedelta(seconds=31)
        ok = await safe.get(f"{origin}/other")
    assert ok.status_code == 200
    assert calls == ["/page", "/robots.txt", "/other"]


async def test_warm_crawl_delay_does_not_sleep_before_returning_deferral() -> None:
    from app.fetch.budget import HostBudget
    from app.fetch.client import FetchRuntime
    from app.fetch.pacing import OriginPacer
    from app.fetch.robots import RobotsCache

    clock = [datetime(2026, 12, 17, 12, 0, tzinfo=UTC)]
    monotonic = [0.0]
    sleeps: list[float] = []

    async def fake_sleep(seconds: float) -> None:
        sleeps.append(seconds)
        monotonic[0] += seconds

    runtime = FetchRuntime(
        budget=HostBudget(now=lambda: clock[0]),
        robots=RobotsCache(monotonic=lambda: monotonic[0]),
        pacer=OriginPacer(sleep=fake_sleep, monotonic=lambda: monotonic[0]),
    )
    origin = "https://crawl-defer.test"

    def handler(request: httpx.Request) -> httpx.Response:
        if request.url.path == "/robots.txt":
            return httpx.Response(
                200,
                text="User-agent: *\nAllow: /\nCrawl-delay: 10\n",
                request=request,
            )
        if request.url.path == "/first":
            return httpx.Response(200, text="ok", headers={"Retry-After": "30"}, request=request)
        raise AssertionError("a deferred target was reached")

    async with build_client(
        inner=httpx.MockTransport(handler),
        resolver=_resolver(),
        runtime=runtime,
        mode=SAFE,
    ) as first:
        assert (await first.get(f"{origin}/first")).status_code == 200
    async with build_client(
        inner=httpx.MockTransport(handler),
        resolver=_resolver(),
        runtime=runtime,
        mode=SAFE,
    ) as second:
        deferred = await second.get(f"{origin}/second")
    assert deferred.status_code == 429
    assert deferred.headers["X-Tea-Host-Budget"] == "deferred"
    assert sleeps == []


async def test_deferred_robots_response_is_not_cached_in_a_race() -> None:
    from app.fetch.robots import RobotsCache

    cache = RobotsCache()

    async def fetch() -> httpx.Response:
        return httpx.Response(429, headers={"X-Tea-Host-Budget": "deferred"})

    rules = await cache.rules("https://race.test", fetch=fetch)
    assert not rules.deny_all
    assert cache.peek("https://race.test") is None


async def test_safe_client_refuses_when_robots_is_rate_limited() -> None:
    from app.fetch.budget import HostBudget
    from app.fetch.client import FetchRuntime

    runtime = FetchRuntime(budget=HostBudget(now=lambda: datetime(2026, 12, 17, 12, 0, tzinfo=UTC)))
    calls: list[str] = []

    def handler(request: httpx.Request) -> httpx.Response:
        calls.append(request.url.path)
        if request.url.path == "/robots.txt":
            return httpx.Response(429, headers={"Retry-After": "30"})
        raise AssertionError("a refused target was reached")

    async with build_client(
        inner=httpx.MockTransport(handler),
        resolver=_resolver({"site.test": [PUBLIC]}),
        runtime=runtime,
    ) as client:
        response = await client.get("https://site.test/page")

    assert response.status_code == 403
    assert response.headers["X-Tea-Fetch-Policy"] == "robots-disallowed"
    assert calls == ["/robots.txt"]
    cached = runtime.robots.peek("https://site.test")
    assert cached is not None and cached.deny_all is True


def test_sitemap_between_user_agent_groups_does_not_merge_them() -> None:
    from app.fetch.robots import _parse

    rules = _parse(
        "User-agent: thedailytea\n"
        "Sitemap: https://site.test/sitemap.xml\n"
        "User-agent: other\n"
        "Disallow: /private\n"
    )
    assert rules.sitemaps == ("https://site.test/sitemap.xml",)
    assert rules.allows("/private")


async def test_host_runtime_is_one_per_process_loop() -> None:
    from app.fetch.client import host_runtime

    assert host_runtime() is host_runtime()
