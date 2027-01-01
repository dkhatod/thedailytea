"""Fetch policy: stealth default, explicit safe opt-out restoring robots."""

from __future__ import annotations

import httpx
import pytest

from app.fetch import USER_AGENT, build_client
from app.fetch.policy import (
    SAFE,
    STEALTH,
    effective_policy,
)
from app.fetch.stealth import ScraplingBackend, StealthUnavailable

PUBLIC = "93.184.215.14"


def _resolver(table: dict[str, list[str]]):
    async def resolve(host: str, port: int) -> list[str]:
        return table.get(host, [PUBLIC])

    return resolve


def test_stealth_is_the_default_when_no_policy_is_stored() -> None:
    decision = effective_policy(None)
    assert decision.mode == STEALTH
    assert decision.reason["kind"] == "fetch_policy"
    assert decision.reason["code"] == "stealth_default"


def test_safe_opt_out_is_explicit_and_structured() -> None:
    decision = effective_policy(SAFE)
    assert decision.mode == SAFE
    assert decision.reason["kind"] == "fetch_policy"
    assert decision.reason["code"] == "safe_opt_out"


def test_unknown_policy_mode_defaults_to_stealth() -> None:
    decision = effective_policy("legacy-or-unknown")
    assert decision.mode == STEALTH
    assert decision.reason["code"] == "stealth_default"


def test_explicit_stealth_is_effective_without_acknowledgement() -> None:
    decision = effective_policy(STEALTH)
    assert decision.mode == STEALTH
    assert decision.reason["code"] == "stealth_default"


async def test_safe_client_checks_robots_and_refuses_a_disallowed_path() -> None:
    calls: list[tuple[str, str]] = []

    def handler(request: httpx.Request) -> httpx.Response:
        calls.append((request.url.host, request.url.path))
        if request.url.path == "/robots.txt":
            return httpx.Response(200, text="User-agent: *\nDisallow: /private\n")
        return httpx.Response(200, text="secret")

    async with build_client(
        inner=httpx.MockTransport(handler), resolver=_resolver({"site.test": [PUBLIC]})
    ) as client:
        response = await client.get("https://site.test/private/page")

    assert response.status_code == 403
    assert response.headers["X-Tea-Fetch-Policy"] == "robots-disallowed"
    assert calls == [("site.test", "/robots.txt")]
    assert "secret" not in response.text


async def test_safe_client_allows_a_path_robots_permits_and_uses_honest_ua() -> None:
    seen_ua: list[str] = []

    def handler(request: httpx.Request) -> httpx.Response:
        if request.url.path == "/robots.txt":
            return httpx.Response(200, text="User-agent: *\nDisallow: /private\n")
        seen_ua.append(request.headers.get("user-agent", ""))
        return httpx.Response(200, text="ok")

    async with build_client(
        inner=httpx.MockTransport(handler), resolver=_resolver({"site.test": [PUBLIC]})
    ) as client:
        response = await client.get("https://site.test/public/page")

    assert response.status_code == 200
    assert response.text == "ok"
    assert seen_ua == [USER_AGENT]


async def test_safe_client_caches_robots_per_origin() -> None:
    robots_calls = 0

    def handler(request: httpx.Request) -> httpx.Response:
        nonlocal robots_calls
        if request.url.path == "/robots.txt":
            robots_calls += 1
            return httpx.Response(200, text="User-agent: *\nAllow: /\n")
        return httpx.Response(200, text="ok")

    async with build_client(
        inner=httpx.MockTransport(handler), resolver=_resolver({"site.test": [PUBLIC]})
    ) as client:
        assert (await client.get("https://site.test/a")).status_code == 200
        assert (await client.get("https://site.test/b")).status_code == 200

    assert robots_calls == 1


async def test_safe_client_refuses_when_robots_is_unreachable_or_5xx() -> None:
    def handler(request: httpx.Request) -> httpx.Response:
        if request.url.path == "/robots.txt":
            return httpx.Response(503)
        raise AssertionError("a refused target was reached")

    async with build_client(
        inner=httpx.MockTransport(handler), resolver=_resolver({"site.test": [PUBLIC]})
    ) as client:
        response = await client.get("https://site.test/page")

    assert response.status_code == 403
    assert response.headers["X-Tea-Fetch-Policy"] == "robots-disallowed"


async def test_stealth_client_does_not_obey_robots() -> None:
    paths: list[str] = []

    def handler(request: httpx.Request) -> httpx.Response:
        paths.append(request.url.path)
        return httpx.Response(200, text="ok")

    async with build_client(
        inner=httpx.MockTransport(handler),
        resolver=_resolver({"site.test": [PUBLIC]}),
        mode=STEALTH,
    ) as client:
        response = await client.get("https://site.test/private/page")

    assert response.status_code == 200
    assert paths == ["/private/page"]


def test_scrapling_backend_is_optional() -> None:
    backend = ScraplingBackend()
    assert isinstance(backend.available, bool)


async def test_scrapling_backend_missing_extra_is_a_typed_unavailable(monkeypatch) -> None:
    import builtins

    real_import = builtins.__import__

    def blocked(name, *args, **kwargs):
        if name.startswith("scrapling"):
            raise ImportError("no scrapling extra")
        return real_import(name, *args, **kwargs)

    monkeypatch.setattr(builtins, "__import__", blocked)
    backend = ScraplingBackend()

    async def check(url: str) -> None:
        return None

    with pytest.raises(StealthUnavailable):
        await backend.render("https://site.test/", 1000, check)
