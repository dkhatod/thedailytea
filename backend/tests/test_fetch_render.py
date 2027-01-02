"""The stealth render door (ADR-0036). No real browser: a fake solver.

The production solver (StealthyFetcher) is covered by the live PoC recorded
in the task file; these tests pin the guard, the timeout and the failure
typing around it.
"""

from __future__ import annotations

import asyncio

import pytest

from app.fetch.render import RenderError, RenderService
from thedailytea_sdk.sdk import RenderedPage

PUBLIC = "93.184.215.14"


def _resolver(table: dict[str, list[str]]):
    async def resolve(host: str, port: int) -> list[str]:
        return table.get(host, [])

    return resolve


def _service(
    result: tuple[str, str, int] = ("<html>ok</html>", "https://x.example/", 200),
    slow_s: float = 0.0,
    table: dict[str, list[str]] | None = None,
    timeout_ms: int = 200,
) -> RenderService:
    async def solver(url: str, timeout_ms: int, check=None, **_) -> tuple[str, str, int]:
        if slow_s:
            await asyncio.sleep(slow_s)
        return result

    return RenderService(
        timeout_ms=timeout_ms,
        solver=solver,
        resolver=_resolver(table or {"x.example": [PUBLIC]}),
    )


async def test_render_returns_page() -> None:
    page = await _service().render("https://x.example/")
    assert page == RenderedPage(html="<html>ok</html>", final_url="https://x.example/", status=200)


async def test_render_timeout_is_typed_timeout() -> None:
    with pytest.raises(RenderError) as e:
        await _service(slow_s=5.0, timeout_ms=100).render("https://x.example/")
    assert (e.value.kind, e.value.detail) == ("timeout", "render timed out")


async def test_solver_exception_is_typed_unreachable() -> None:
    async def boom(url: str, timeout_ms: int, check=None, **_) -> tuple[str, str, int]:
        raise RuntimeError("browser exploded")

    service = RenderService(
        timeout_ms=200, solver=boom, resolver=_resolver({"x.example": [PUBLIC]})
    )
    with pytest.raises(RenderError) as e:
        await service.render("https://x.example/")
    assert (e.value.kind, e.value.detail) == ("unreachable", "RuntimeError")


@pytest.mark.parametrize(
    "url",
    [
        "ftp://x.example/",
        "not-a-url",
        "https://127.0.0.1/",
        "https://169.254.169.254/latest/meta-data/",
        "https://nohost.invalid/",
    ],
)
async def test_entry_point_guard(url: str) -> None:
    table = {
        "x.example": [PUBLIC],
        "127.0.0.1": ["127.0.0.1"],
        "169.254.169.254": ["169.254.169.254"],
    }
    service = _service(table=table)
    with pytest.raises(RenderError) as e:
        await service.render(url)
    assert e.value.kind == "unreachable"


async def test_page_over_size_cap_is_typed_unreachable() -> None:
    big = ("x" * (10 * 1024 * 1024 + 1), "https://x.example/", 200)
    with pytest.raises(RenderError) as e:
        await _service(big).render("https://x.example/")
    assert e.value.kind == "unreachable"
