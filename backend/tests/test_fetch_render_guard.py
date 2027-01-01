"""Render SSRF guard regressions. No real browser: fake solvers and routes."""

from __future__ import annotations

from typing import Any

import pytest

from app.fetch.render import RenderError, RenderService

PUBLIC = "93.184.215.14"


def _resolver(table: dict[str, list[str]]):
    async def resolve(host: str, port: int) -> list[str]:
        return table.get(host, [])

    return resolve


def _service(
    result: tuple[str, str, int], table: dict[str, list[str]], timeout_ms: int = 200
) -> RenderService:
    async def solver(url: str, timeout_ms: int, check=None, **_) -> tuple[str, str, int]:
        return result

    return RenderService(timeout_ms=timeout_ms, solver=solver, resolver=_resolver(table))


async def test_a_private_final_url_is_refused() -> None:
    table = {"x.example": [PUBLIC], "169.254.169.254": ["169.254.169.254"]}
    service = _service(
        result=("<html>secret</html>", "http://169.254.169.254/latest/meta-data/", 200),
        table=table,
    )
    with pytest.raises(RenderError) as e:
        await service.render("https://x.example/")
    assert (e.value.kind, e.value.detail) == (
        "unreachable",
        "destination not allowed: 169.254.169.254",
    )


async def test_a_render_redirect_through_the_guard_is_refused() -> None:
    table = {"x.example": [PUBLIC], "169.254.169.254": ["169.254.169.254"]}
    seen: list[str] = []

    async def solver(url: str, timeout_ms: int, check, **_) -> tuple[str, str, int]:
        await check(url)
        seen.append(url)
        redirect = "http://169.254.169.254/latest/meta-data/"
        seen.append(redirect)
        await check(redirect)
        return ("<html>secret</html>", redirect, 200)

    service = RenderService(timeout_ms=200, solver=solver, resolver=_resolver(table))
    with pytest.raises(RenderError) as e:
        await service.render("https://x.example/")
    assert seen == ["https://x.example/", "http://169.254.169.254/latest/meta-data/"]
    assert (e.value.kind, e.value.detail) == (
        "unreachable",
        "destination not allowed: 169.254.169.254",
    )


async def test_a_public_subresource_passes_the_guard() -> None:
    table = {"x.example": [PUBLIC], "cdn.test": [PUBLIC]}
    seen: list[str] = []

    async def solver(url: str, timeout_ms: int, check, **_) -> tuple[str, str, int]:
        await check(url)
        await check("https://cdn.test/script.js")
        seen.append(url)
        return ("<html>ok</html>", url, 200)

    service = RenderService(timeout_ms=200, solver=solver, resolver=_resolver(table))
    page = await service.render("https://x.example/")
    assert page.html == "<html>ok</html>"
    assert seen == ["https://x.example/"]


async def test_entry_guard_resolves_the_url_port() -> None:
    ports: list[tuple[str, int]] = []

    async def resolver(host: str, port: int) -> list[str]:
        ports.append((host, port))
        return [PUBLIC]

    async def solver(url: str, timeout_ms: int, check=None, **_) -> tuple[str, str, int]:
        return ("<html>ok</html>", url, 200)

    service = RenderService(timeout_ms=200, solver=solver, resolver=resolver)
    await service.render("http://x.example:8080/")
    assert ports and all(entry == ("x.example", 8080) for entry in ports)


async def test_page_setup_guards_every_browser_request() -> None:
    from app.fetch.render import _page_setup

    table = {
        "x.example": [PUBLIC],
        "cdn.test": [PUBLIC],
        "169.254.169.254": ["169.254.169.254"],
    }
    service = RenderService(timeout_ms=200, resolver=_resolver(table))
    handlers: dict[str, Any] = {}

    class FakePage:
        async def route(self, pattern: str, handler) -> None:
            handlers[pattern] = handler

    await _page_setup(service._check)(FakePage())
    handler = handlers["**/*"]

    class FakeRequest:
        def __init__(self, url: str) -> None:
            self.url = url

    class FakeRoute:
        def __init__(self, url: str) -> None:
            self.request = FakeRequest(url)
            self.aborted = False
            self.fallbacked = False

        async def abort(self) -> None:
            self.aborted = True

        async def fallback(self) -> None:
            self.fallbacked = True

    allowed = FakeRoute("https://cdn.test/script.js")
    await handler(allowed)
    assert allowed.fallbacked and not allowed.aborted

    blocked = FakeRoute("http://169.254.169.254/latest/meta-data/")
    await handler(blocked)
    assert blocked.aborted and not blocked.fallbacked

    private_scheme = FakeRoute("ftp://x.example/file")
    await handler(private_scheme)
    assert private_scheme.aborted and not private_scheme.fallbacked
