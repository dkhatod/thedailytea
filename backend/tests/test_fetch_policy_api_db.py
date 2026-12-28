"""Per-account fetch policy API and non-mutating discovery route (real DB)."""

from __future__ import annotations

import datetime as dt
import uuid

import httpx
import pytest
from sqlalchemy import text
from sqlalchemy.ext.asyncio import AsyncSession

from app.fetch import FetchMode, build_client
from app.fetch.scope import TransportScope
from tests.feeds import feed
from tests.fixtures_app import app_with_client
from tests.support import make_user

pytestmark = pytest.mark.slow

URL = "/v1/me/fetch-policy"
DISCOVER = "/v1/sources/discover"
PUBLIC = "93.184.215.14"
RSS = (
    b'<rss version="2.0"><channel><title>T</title><item><title>One</title>'
    b"<link>https://site.test/1</link><guid>1</guid>"
    b"<description>Full body for one.</description></item></channel></rss>"
)


async def reader(client: httpx.AsyncClient, session: AsyncSession) -> uuid.UUID:
    user_id = await make_user(session)
    raw, digest = __import__(
        "app.core.auth.tokens", fromlist=["new_session_token"]
    ).new_session_token()
    await session.execute(
        text(
            "INSERT INTO sessions (user_id, token_hash, expires_at)"
            " VALUES (:u, CAST(:h AS bytea), :e)"
        ),
        {"u": user_id, "h": digest, "e": dt.datetime.now(dt.UTC) + dt.timedelta(days=1)},
    )
    await session.commit()
    client.cookies.set("tdt_session", raw)
    return user_id


async def test_fetch_policy_defaults_stealth_and_safe_is_explicit_opt_out(database) -> None:
    async with app_with_client(database) as (_app, client):
        session = database.session_factory()
        async with session:
            user = await reader(client, session)
            first = await client.get(URL)
            assert first.status_code == 200, first.text
            assert first.headers["cache-control"] == "private, no-store"
            body = first.json()
            assert body["mode"] == "stealth"
            assert body["warning_version"] == "stealth-opt-out-v1"
            assert body["warning"]
            assert "acknowledged_at" not in body
            assert body["reason"]["code"] == "stealth_default"

            legacy_ack = await client.put(
                URL,
                json={
                    "mode": "stealth",
                    "acknowledge_warning": True,
                    "warning_version": "stealth-fetch-v1",
                },
            )
            assert legacy_ack.status_code == 422
            assert (await client.get(URL)).json()["mode"] == "stealth"

            opted_out = await client.put(URL, json={"mode": "safe"})
            assert opted_out.status_code == 200, opted_out.text
            opted_body = opted_out.json()
            assert opted_body["mode"] == "safe"
            assert opted_body["reason"]["code"] == "safe_opt_out"
            row = await session.execute(
                text("SELECT fetch_policy FROM users WHERE id = :u"),
                {"u": user},
            )
            assert row.scalar_one() == "safe"

            other = await make_user(session)
            await session.commit()
            other_row = await session.execute(
                text("SELECT fetch_policy FROM users WHERE id = :u"), {"u": other}
            )
            assert other_row.scalar_one() == "stealth"

            back = await client.put(URL, json={"mode": "stealth"})
            assert back.status_code == 200
            assert back.json()["mode"] == "stealth"
            assert back.json()["reason"]["code"] == "stealth_default"


async def test_source_preview_obeys_robots_through_the_real_http_factory(
    database, monkeypatch: pytest.MonkeyPatch
) -> None:
    calls: list[tuple[str, str]] = []
    feed_bytes = feed(("one", "One story"))

    def handler(request: httpx.Request) -> httpx.Response:
        calls.append((request.url.host, request.url.path))
        if request.url.path == "/robots.txt":
            if request.url.host == "tracker.test":
                return httpx.Response(200, text="User-agent: *\nDisallow: /private/\n")
            return httpx.Response(200, text="User-agent: *\nDisallow: /\n")
        if request.url.host == "tracker.test":
            return httpx.Response(
                200, content=feed_bytes, headers={"content-type": "application/rss+xml"}
            )
        if request.url.host == "api.spotify.com" and request.url.path == "/v1/me":
            return httpx.Response(200, json={"id": "spotify-user"})
        return httpx.Response(500)

    async def resolver(host: str, port: int) -> list[str]:
        return [PUBLIC]

    def fake_build(
        *, timeout_s: float = 15.0, scope: TransportScope = "content"
    ) -> httpx.AsyncClient:
        return build_client(
            timeout_s=timeout_s,
            scope=scope,
            inner=httpx.MockTransport(handler),
            resolver=resolver,
        )

    monkeypatch.setattr("app.main.build_client", fake_build)
    async with app_with_client(database) as (app, client):
        session = database.session_factory()
        async with session:
            await reader(client, session)
            denied = await client.post(
                "/v1/sources/preview",
                json={"input": "https://tracker.test/private/feed.xml"},
            )
            assert denied.status_code == 200, denied.text
            denied_body = denied.json()
            assert denied_body["state"] == "forbidden"
            assert denied_body["available"] is False
            assert calls == [("tracker.test", "/robots.txt")]
            allowed = await client.post(
                "/v1/sources/preview",
                json={"input": "https://tracker.test/public/feed.xml"},
            )
            assert allowed.status_code == 200, allowed.text
            allowed_body = allowed.json()
            assert allowed_body["state"] == "ok"
            assert allowed_body["available"] is True
            assert calls == [
                ("tracker.test", "/robots.txt"),
                ("tracker.test", "/robots.txt"),
                ("tracker.test", "/public/feed.xml"),
            ]
            async with app.state.provider_http_factory() as http:
                provider = await http.get("https://api.spotify.com/v1/me")
            assert provider.status_code == 200
            assert ("api.spotify.com", "/robots.txt") not in calls
            async with app.state.provider_http_factory() as http:
                blocked = await http.get("https://api.spotify.com/share/abc")
            assert blocked.status_code == 403
            assert blocked.headers["X-Tea-Fetch-Policy"] == "robots-disallowed"
            assert ("api.spotify.com", "/robots.txt") in calls
            assert ("api.spotify.com", "/share/abc") not in calls


async def test_discovery_returns_candidates_without_creating_a_source(
    database, monkeypatch: pytest.MonkeyPatch
) -> None:
    paths: list[str] = []

    def handler(request: httpx.Request) -> httpx.Response:
        paths.append(request.url.path)
        if request.url.path == "/robots.txt":
            return httpx.Response(404)
        if request.url.path == "/":
            return httpx.Response(
                200,
                text=(
                    '<html><link rel="alternate" type="application/rss+xml"'
                    ' href="/feed.xml"></html>'
                ),
                headers={"content-type": "text/html"},
            )
        if request.url.path == "/feed.xml":
            return httpx.Response(200, content=RSS)
        return httpx.Response(404)

    async def resolver(host: str, port: int) -> list[str]:
        return [PUBLIC]

    def fake_build(*, mode: FetchMode = "safe", **kwargs: object) -> httpx.AsyncClient:
        return build_client(
            mode=mode,
            inner=httpx.MockTransport(handler),
            resolver=resolver,
        )

    monkeypatch.setattr("app.services.feed_discovery.build_client", fake_build)
    async with app_with_client(database) as (_app, client):
        session = database.session_factory()
        async with session:
            user = await reader(client, session)
            before = await session.scalar(
                text("SELECT count(*) FROM sources WHERE user_id = :u"), {"u": user}
            )
            default = await client.post(DISCOVER, json={"url": "https://site.test/"})
            assert default.status_code == 200, default.text
            assert default.json()["policy"]["mode"] == "stealth"
            assert "/rss" in paths

            opted = await client.put(URL, json={"mode": "safe"})
            assert opted.status_code == 200, opted.text
            paths.clear()
            response = await client.post(DISCOVER, json={"url": "https://site.test/"})
            assert response.status_code == 200, response.text
            body = response.json()
            assert body["policy"]["mode"] == "safe"
            assert body["policy"]["reason"]["code"] == "safe_opt_out"
            assert [c["url"] for c in body["candidates"]] == ["https://site.test/feed.xml"]
            assert body["candidates"][0]["sample_items"][0]["title"] == "One"
            after = await session.scalar(
                text("SELECT count(*) FROM sources WHERE user_id = :u"), {"u": user}
            )
            assert before == after == 0
            assert "/rss" not in paths
