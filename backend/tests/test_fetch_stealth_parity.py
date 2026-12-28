"""Stealth opt-out-default parity: honest availability, Cloudflare default, docs."""

from __future__ import annotations

import builtins
import importlib.util
import sys
import types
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
from app.services.ingest_context import HostContext

ROOT = Path(__file__).resolve().parents[2]
PUBLIC = "93.184.215.14"


def _resolver(table: dict[str, list[str]]):
    async def resolve(host: str, port: int) -> list[str]:
        return table.get(host, [])

    return resolve


def _block_import(
    monkeypatch: pytest.MonkeyPatch, name: str = "scrapling", missing: str = "playwright_blocker"
) -> None:
    real_import = builtins.__import__

    def blocked(import_name: str, *args: Any, **kwargs: Any) -> Any:
        if import_name == name or import_name.startswith(f"{name}."):
            raise ImportError("blocked", name=missing)
        return real_import(import_name, *args, **kwargs)

    monkeypatch.setattr(builtins, "__import__", blocked)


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
    _block_import(monkeypatch)
    backend = ScraplingBackend()
    assert backend.available is False
    state = state_from_row({})
    assert state.stealth_available is False
    assert state.stealth_engine is None


def test_available_is_true_when_fetcher_import_resolves(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    _fake_fetcher(monkeypatch, [])
    assert ScraplingBackend().available is True


def test_available_is_false_when_scrapling_import_fails(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    _block_import(monkeypatch, name="scrapling", missing="scrapling")
    assert ScraplingBackend().available is False


def test_import_failure_with_module_present_is_unavailable(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    pkg = tmp_path / "scrapling"
    (pkg / "fetchers").mkdir(parents=True)
    (pkg / "__init__.py").write_text("")
    (pkg / "fetchers" / "__init__.py").write_text(
        "import playwright_blocker\nfrom .stealth_chrome import StealthyFetcher\n"
    )
    (pkg / "fetchers" / "stealth_chrome.py").write_text("class StealthyFetcher: pass\n")
    (tmp_path / "playwright_blocker.py").write_text("raise ImportError('blocked')\n")
    saved = {
        name: mod
        for name, mod in sys.modules.items()
        if name == "scrapling" or name.startswith("scrapling.") or name == "playwright_blocker"
    }
    for name in saved:
        del sys.modules[name]
    try:
        monkeypatch.syspath_prepend(str(tmp_path))
        importlib.invalidate_caches()
        assert importlib.util.find_spec("playwright_blocker") is not None
        assert ScraplingBackend().available is False
    finally:
        for name in list(sys.modules):
            if name == "scrapling" or name.startswith("scrapling.") or name == "playwright_blocker":
                del sys.modules[name]
        sys.modules.update(saved)


async def test_unavailable_render_names_missing_module_and_fix(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    _block_import(monkeypatch)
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


async def test_backend_solve_cloudflare_defaults_on_and_can_be_disabled(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    calls: list[tuple[str, dict[str, Any]]] = []
    _fake_fetcher(monkeypatch, calls)
    backend = ScraplingBackend()

    async def check(url: str) -> None:
        if "169.254.169.254" in url:
            raise RuntimeError("blocked")

    await backend.render("https://site.test/", 1000, check)
    await backend.render("https://site.test/", 1000, check, solve_cloudflare=False)
    assert calls[0][1]["solve_cloudflare"] is True
    assert calls[1][1]["solve_cloudflare"] is False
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

    async def check(url: str) -> None:
        return None

    with pytest.raises(StealthUnavailable) as exc:
        await ScraplingBackend().render("https://site.test/", 1000, check)
    assert "playwright install chromium" in str(exc.value)
    assert "INSTALL_STEALTH=1" in str(exc.value)


async def test_render_service_defaults_cloudflare_on_and_forwards_disable() -> None:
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
    await service.render("https://x.example/", solve_cloudflare=False)
    assert seen == [True, False]


async def test_render_gate_solves_cloudflare_by_default_and_refuses_safe_opt_out() -> None:
    seen: list[tuple[str, bool]] = []

    async def render(url: str, *, solve_cloudflare: bool = False) -> RenderedPage:
        seen.append((url, solve_cloudflare))
        return RenderedPage(html="<html>ok</html>", final_url=url, status=200)

    plugin = _declared_plugin()
    gated = _render_for_policy(render, policy=effective_policy(None), plugin=plugin)
    await gated("https://site.test/")
    assert seen == [("https://site.test/", True)]

    safe = _render_for_policy(render, policy=effective_policy(SAFE), plugin=plugin)
    with pytest.raises(RenderError) as exc:
        await safe("https://site.test/")
    assert exc.value.detail == "stealth render disabled by safe opt-out"
    assert seen == [("https://site.test/", True)]


async def test_plugin_context_render_solves_cloudflare_by_default_and_refuses_safe() -> None:
    seen: list[tuple[str, bool]] = []

    async def render(url: str, *, solve_cloudflare: bool = False) -> RenderedPage:
        seen.append((url, solve_cloudflare))
        return RenderedPage(html="<html>ok</html>", final_url=url, status=200)

    async def fetch(ctx: Any, config: Any) -> None:
        await ctx.render("https://site.test/")

    plugin = _declared_plugin()
    async with httpx.AsyncClient() as http:
        ctx = HostContext(
            http=http,
            render=_render_for_policy(render, policy=effective_policy(None), plugin=plugin),
        )
        await fetch(ctx, {})
        safe = HostContext(
            http=http,
            render=_render_for_policy(render, policy=effective_policy(SAFE), plugin=plugin),
        )
        with pytest.raises(RenderError):
            await fetch(safe, {})
    assert seen == [("https://site.test/", True)]


async def test_recipe_render_path_solves_cloudflare_when_policy_allows(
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


async def test_recipe_fetch_client_mode_follows_policy_allowance(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    from contextlib import asynccontextmanager

    from app.services import recipe_preview

    modes: list[object] = []

    @asynccontextmanager
    async def fake_build(**kwargs: Any) -> Any:
        modes.append(kwargs.get("mode"))
        async with httpx.AsyncClient(
            transport=httpx.MockTransport(lambda request: httpx.Response(200, text="<html></html>"))
        ) as client:
            yield client

    monkeypatch.setattr(recipe_preview, "build_client", fake_build)
    recipe = ScrapeRecipe(url="https://site.test/", items="article", fields={})
    await recipe_preview.fetch_page(recipe, allow_stealth_render=True)
    await recipe_preview.fetch_page(recipe, allow_stealth_render=False)
    assert modes == [STEALTH, SAFE]


async def test_discovery_default_render_solves_cloudflare(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    from app.services import feed_discovery as fd

    seen: list[tuple[str, bool]] = []
    policy = effective_policy(None)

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
    await fd.discover_feeds_for_user(cast(Any, None), user_id=cast(Any, None), url="https://x/")
    assert seen == [("https://x/", True)]


async def test_discovery_safe_opt_out_never_constructs_renderer(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    from app.services import feed_discovery as fd

    policy = effective_policy(SAFE)

    async def fake_policy(*args: Any, **kwargs: Any) -> Any:
        return policy

    class FakeClient:
        async def __aenter__(self) -> FakeClient:
            return self

        async def __aexit__(self, *args: Any) -> bool:
            return False

        async def get(self, url: str, follow_redirects: bool = True) -> Any:
            raise httpx.ConnectError("unreachable")

    class NoRenderService:
        def __init__(self, timeout_ms: int = 1000) -> None:
            raise AssertionError("safe opt-out must not construct a renderer")

    monkeypatch.setattr(fd, "resolve_effective_policy", fake_policy)
    monkeypatch.setattr(fd, "build_client", lambda **kwargs: FakeClient())
    monkeypatch.setattr(fd, "RenderService", NoRenderService)
    result = await fd.discover_feeds_for_user(
        cast(Any, None), user_id=cast(Any, None), url="https://x/"
    )
    assert result["policy"]["mode"] == "safe"


def test_warning_notice_discloses_default_and_safe_opt_out() -> None:
    text = WARNING_TEXT.lower()
    assert "default" in text
    assert "safe" in text
    assert "robots" in text
    assert "cloudflare" in text
    assert WARNING_VERSION == "stealth-fetch-v2"


def test_dockerfile_defaults_stealth_on_with_lean_opt_out() -> None:
    text = (ROOT / "backend" / "Dockerfile").read_text(encoding="utf-8")
    assert "ARG INSTALL_STEALTH=1" in text
    assert "--extra stealth" in text
    assert "playwright install chromium" in text
    assert 'if [ "$INSTALL_STEALTH" = "1" ]' in text


def test_compose_and_env_examples_default_stealth_on_and_lean_opt_out() -> None:
    compose = (ROOT / "compose.yaml").read_text(encoding="utf-8")
    assert compose.count("INSTALL_STEALTH: ${INSTALL_STEALTH:-1}") == 3
    for name in (".env.example", ".env.docker.example"):
        env = (ROOT / name).read_text(encoding="utf-8")
        assert "INSTALL_STEALTH=1" in env
        assert "INSTALL_STEALTH=0" in env
        assert "uv sync --extra stealth" in env
        assert "playwright install chromium" in env


def test_default_policy_is_stealth_and_safe_is_explicit_opt_out() -> None:
    default = effective_policy(None)
    assert default.mode == STEALTH
    assert default.reason["code"] == "stealth_default"
    safe = effective_policy(SAFE)
    assert safe.mode == SAFE
    assert safe.reason["code"] == "safe_opt_out"
