"""Stealth opt-in parity: honest availability, Cloudflare opt-in, install docs."""

from __future__ import annotations

import importlib.util
import sys
import types
from datetime import UTC, datetime
from pathlib import Path
from typing import Any, cast

import httpx
import pytest

from app.fetch.policy import (
    SAFE,
    STEALTH,
    WARNING_TEXT,
    WARNING_VERSION,
    effective_policy,
)
from app.fetch.render import RenderError, RenderService
from app.fetch.stealth import ScraplingBackend, StealthUnavailable
from app.plugins.sdk import (
    PluginManifest,
    ProviderCapabilities,
    RenderedPage,
    ScrapeRecipe,
)
from app.services.fetch_policy import state_from_row
from app.services.ingest import _render_for_policy

ROOT = Path(__file__).resolve().parents[2]
PUBLIC = "93.184.215.14"


def _resolver(table: dict[str, list[str]]):
    async def resolve(host: str, port: int) -> list[str]:
        return table.get(host, [])

    return resolve


def _set_specs(monkeypatch: pytest.MonkeyPatch, missing: set[str]) -> None:
    def fake_spec(name: str, package: str | None = None) -> object | None:
        return None if name in missing else object()

    monkeypatch.setattr(importlib.util, "find_spec", fake_spec)


def _fake_fetcher(monkeypatch: pytest.MonkeyPatch, calls: list[tuple[str, dict[str, Any]]]):
    class FakeStealthyFetcher:
        @classmethod
        async def async_fetch(cls, url: str, **kwargs: Any) -> object:
            calls.append((url, kwargs))
            return types.SimpleNamespace(html_content="<html>ok</html>", url=url, status=200)

    fetchers = types.ModuleType("scrapling.fetchers")
    cast(Any, fetchers).StealthyFetcher = FakeStealthyFetcher
    root = types.ModuleType("scrapling")
    cast(Any, root).__path__ = []
    cast(Any, root).fetchers = fetchers
    monkeypatch.setitem(sys.modules, "scrapling", root)
    monkeypatch.setitem(sys.modules, "scrapling.fetchers", fetchers)
    _set_specs(monkeypatch, set())


def _declared_plugin() -> Any:
    manifest = PluginManifest(
        id="demo",
        name="Demo",
        version="1",
        sdk=">=1.0,<2.0",
        produces=("article@1",),
        capabilities=ProviderCapabilities(render=True),
    )
    return types.SimpleNamespace(manifest=manifest)


def test_available_is_false_when_fetcher_dependency_is_missing(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    _set_specs(monkeypatch, {"playwright_blocker"})
    backend = ScraplingBackend()
    assert backend.available is False
    state = state_from_row({})
    assert state.stealth_available is False
    assert state.stealth_engine is None


def test_available_is_true_only_when_all_dependencies_resolve(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    _set_specs(monkeypatch, set())
    assert ScraplingBackend().available is True
    _set_specs(monkeypatch, {"scrapling"})
    assert ScraplingBackend().available is False


def test_find_spec_error_is_treated_as_unavailable(monkeypatch: pytest.MonkeyPatch) -> None:
    def broken(name: str, package: str | None = None) -> object | None:
        raise ValueError("malformed module name")

    monkeypatch.setattr(importlib.util, "find_spec", broken)
    assert ScraplingBackend().available is False


async def test_unavailable_render_names_missing_module_and_fix(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    _set_specs(monkeypatch, {"playwright_blocker"})
    backend = ScraplingBackend()

    async def check(url: str) -> None:
        return None

    with pytest.raises(StealthUnavailable) as exc:
        await backend.render("https://site.test/", 1000, check)
    detail = str(exc.value)
    assert "playwright_blocker" in detail
    assert "uv sync --extra stealth" in detail
    assert "playwright install chromium" in detail
    assert "INSTALL_STEALTH=1" in detail


async def test_backend_solve_cloudflare_is_opt_in_and_preserves_options(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    calls: list[tuple[str, dict[str, Any]]] = []
    _fake_fetcher(monkeypatch, calls)
    backend = ScraplingBackend()

    async def check(url: str) -> None:
        if "169.254.169.254" in url:
            raise RuntimeError("blocked")

    await backend.render("https://site.test/", 1000, check)
    await backend.render("https://site.test/", 1000, check, solve_cloudflare=True)
    assert calls[0][1]["solve_cloudflare"] is False
    assert calls[1][1]["solve_cloudflare"] is True
    for _, kwargs in calls:
        assert kwargs["headless"] is True
        assert kwargs["disable_resources"] is True
        assert kwargs["block_ads"] is True
        assert kwargs["hide_canvas"] is True
        assert kwargs["block_webrtc"] is True
        assert kwargs["retries"] == 1
        assert kwargs["timeout"] == 1000

    setup = calls[0][1]["page_setup"]
    handlers: dict[str, Any] = {}

    class FakePage:
        async def route(self, pattern: str, handler: Any) -> None:
            handlers[pattern] = handler

    await setup(FakePage())
    handler = handlers["**/*"]

    class Request:
        def __init__(self, url: str) -> None:
            self.url = url

    class Route:
        def __init__(self, url: str) -> None:
            self.request = Request(url)
            self.aborted = False
            self.fallbacked = False

        async def abort(self) -> None:
            self.aborted = True

        async def fallback(self) -> None:
            self.fallbacked = True

    allowed = Route("https://cdn.test/app.js")
    await handler(allowed)
    assert allowed.fallbacked and not allowed.aborted
    blocked = Route("http://169.254.169.254/latest/meta-data/")
    await handler(blocked)
    assert blocked.aborted and not blocked.fallbacked


async def test_missing_browser_error_carries_fix_hint(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    class FakeStealthyFetcher:
        @classmethod
        async def async_fetch(cls, url: str, **kwargs: Any) -> object:
            raise RuntimeError(
                "Executable doesn't exist at /opt/ms-playwright/chromium-1248; "
                "run playwright install"
            )

    fetchers = types.ModuleType("scrapling.fetchers")
    cast(Any, fetchers).StealthyFetcher = FakeStealthyFetcher
    root = types.ModuleType("scrapling")
    cast(Any, root).__path__ = []
    cast(Any, root).fetchers = fetchers
    monkeypatch.setitem(sys.modules, "scrapling", root)
    monkeypatch.setitem(sys.modules, "scrapling.fetchers", fetchers)
    _set_specs(monkeypatch, set())

    async def check(url: str) -> None:
        return None

    with pytest.raises(StealthUnavailable) as exc:
        await ScraplingBackend().render("https://site.test/", 1000, check)
    assert "playwright install chromium" in str(exc.value)
    assert "INSTALL_STEALTH=1" in str(exc.value)


async def test_render_service_defaults_cloudflare_off_and_forwards_opt_in() -> None:
    seen: list[bool] = []

    async def solver(
        url: str, timeout_ms: int, check: Any, solve_cloudflare: bool = False
    ) -> tuple[str, str, int]:
        seen.append(solve_cloudflare)
        return ("<html>ok</html>", url, 200)

    service = RenderService(
        timeout_ms=200,
        solver=solver,
        resolver=_resolver({"x.example": [PUBLIC]}),
    )
    await service.render("https://x.example/")
    await service.render("https://x.example/", solve_cloudflare=True)
    assert seen == [False, True]


async def test_render_gate_solves_cloudflare_only_for_acknowledged_stealth() -> None:
    seen: list[tuple[str, bool]] = []

    async def render(url: str, *, solve_cloudflare: bool = False) -> RenderedPage:
        seen.append((url, solve_cloudflare))
        return RenderedPage(html="<html>ok</html>", final_url=url, status=200)

    plugin = _declared_plugin()
    safe = _render_for_policy(render, policy=effective_policy(None), plugin=plugin)
    with pytest.raises(RenderError):
        await safe("https://site.test/")
    unacknowledged = _render_for_policy(
        render,
        policy=effective_policy(STEALTH, WARNING_VERSION, None),
        plugin=plugin,
    )
    with pytest.raises(RenderError):
        await unacknowledged("https://site.test/")
    assert seen == []

    stealth = effective_policy(STEALTH, WARNING_VERSION, datetime.now(UTC))
    gated = _render_for_policy(render, policy=stealth, plugin=plugin)
    await gated("https://site.test/")
    assert seen == [("https://site.test/", True)]


async def test_recipe_render_path_solves_cloudflare_when_opted_in(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    seen: list[tuple[str, bool]] = []

    class FakeRenderService:
        def __init__(self, timeout_ms: int = 1000) -> None:
            self.timeout_ms = timeout_ms

        async def render(self, url: str, *, solve_cloudflare: bool = False) -> RenderedPage:
            seen.append((url, solve_cloudflare))
            return RenderedPage(html="<html>ok</html>", final_url=url, status=200)

    monkeypatch.setattr("app.fetch.render.RenderService", FakeRenderService)
    from app.services.recipe_preview import _renderer

    recipe = ScrapeRecipe(url="https://site.test/", items="article", fields={}, mode="render")
    assert _renderer(recipe, allow_stealth_render=False) is None
    renderer = _renderer(recipe, allow_stealth_render=True)
    assert renderer is not None
    await renderer("https://site.test/")
    assert seen == [("https://site.test/", True)]


async def test_discovery_opt_in_render_solves_cloudflare(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    from app.services import feed_discovery as fd

    seen: list[tuple[str, bool]] = []
    policy = effective_policy(STEALTH, WARNING_VERSION, datetime.now(UTC))

    async def fake_policy(*args: Any, **kwargs: Any) -> Any:
        return policy

    class FakeClient:
        async def __aenter__(self) -> FakeClient:
            return self

        async def __aexit__(self, *args: Any) -> bool:
            return False

        async def get(self, url: str, follow_redirects: bool = True) -> Any:
            raise httpx.ConnectError("unreachable")

    class FakeRenderService:
        def __init__(self, timeout_ms: int = 1000) -> None:
            self.available = True

        async def render(self, url: str, *, solve_cloudflare: bool = False) -> RenderedPage:
            seen.append((url, solve_cloudflare))
            return RenderedPage(html="<html>no feed</html>", final_url=url, status=200)

    monkeypatch.setattr(fd, "resolve_effective_policy", fake_policy)
    monkeypatch.setattr(fd, "build_client", lambda **kwargs: FakeClient())
    monkeypatch.setattr(fd, "RenderService", FakeRenderService)
    await fd.discover_feeds_for_user(None, user_id=None, url="https://site.test/")  # type: ignore[arg-type]
    assert seen == [("https://site.test/", True)]


def test_warning_text_discloses_cloudflare_challenge_solving() -> None:
    text = WARNING_TEXT.lower()
    assert "cloudflare" in text
    assert "challenge" in text
    assert WARNING_VERSION == "stealth-fetch-v1"


def test_dockerfile_defaults_stealth_off_and_has_opt_in_recipe() -> None:
    text = (ROOT / "backend" / "Dockerfile").read_text(encoding="utf-8")
    assert "ARG INSTALL_STEALTH=0" in text
    assert "--extra stealth" in text
    assert "playwright install chromium" in text
    assert 'if [ "$INSTALL_STEALTH" = "1" ]' in text


def test_compose_and_env_examples_expose_opt_in_build_arg() -> None:
    compose = (ROOT / "compose.yaml").read_text(encoding="utf-8")
    assert compose.count("INSTALL_STEALTH: ${INSTALL_STEALTH:-0}") == 3
    for name in (".env.example", ".env.docker.example"):
        env = (ROOT / name).read_text(encoding="utf-8")
        assert "INSTALL_STEALTH=1" in env
        assert "uv sync --extra stealth" in env
        assert "playwright install chromium" in env


def test_safe_default_policy_is_unchanged() -> None:
    decision = effective_policy(None)
    assert decision.mode == SAFE
    assert decision.reason["code"] == "safe_default"
