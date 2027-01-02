"""Opt-out default stealth policy: stealth default, explicit safe opt-out, guards intact."""

from __future__ import annotations

import sys
import types
from pathlib import Path
from typing import Any, cast

import httpx
import pytest
from pydantic import ValidationError

from app.api.v1.fetch_policy import FetchPolicyOut, FetchPolicyUpdate
from app.fetch.policy import (
    SAFE,
    STEALTH,
    WARNING_TEXT,
    WARNING_VERSION,
    effective_policy,
)
from app.fetch.render import RenderError, RenderService
from app.fetch.stealth import ScraplingBackend
from app.models.accounts import users
from app.models.sources import source_runs
from app.services.fetch_policy import decision_for_source, state_from_row
from app.services.ingest import _render_for_policy
from app.services.ingest_context import HostContext
from thedailytea_sdk.sdk import (
    PluginManifest,
    ProviderCapabilities,
    RenderedPage,
    ScrapeRecipe,
)

ROOT = Path(__file__).resolve().parents[2]
PUBLIC = "93.184.215.14"


def _resolver(table: dict[str, list[str]]):
    async def resolve(host: str, port: int) -> list[str]:
        return table.get(host, [])

    return resolve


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


def _plugin(*, render: bool = True) -> Any:
    manifest = PluginManifest(
        id="demo",
        name="Demo",
        version="1",
        sdk=">=1.0,<2.0",
        produces=("article@1",),
        capabilities=ProviderCapabilities(render=render),
    )
    return types.SimpleNamespace(manifest=manifest)


def test_default_fetch_policy_is_stealth_without_acknowledgement() -> None:
    for mode in (None, STEALTH, "unknown", ""):
        decision = effective_policy(mode)
        assert decision.mode == STEALTH
        assert decision.reason["kind"] == "fetch_policy"
        assert decision.reason["code"] == "stealth_default"


def test_safe_mode_is_explicit_opt_out() -> None:
    decision = effective_policy(SAFE)
    assert decision.mode == SAFE
    assert decision.reason["kind"] == "fetch_policy"
    assert decision.reason["code"] == "safe_opt_out"


def test_state_from_row_defaults_to_stealth_and_marks_safe_opt_out() -> None:
    default = state_from_row({})
    assert default.mode == STEALTH
    assert default.reason["code"] == "stealth_default"
    assert default.warning_version == WARNING_VERSION
    assert default.warning_text == WARNING_TEXT
    assert not hasattr(default, "acknowledged_at")
    opted_out = state_from_row({"fetch_policy": "safe"})
    assert opted_out.mode == SAFE
    assert opted_out.reason["code"] == "safe_opt_out"


def test_decision_for_source_defaults_to_stealth_and_honors_opt_out() -> None:
    assert decision_for_source(types.SimpleNamespace()).mode == STEALTH
    opted_out = types.SimpleNamespace(fetch_policy="safe")
    assert decision_for_source(opted_out).mode == SAFE


def test_warning_text_is_opt_out_and_discloses_cloudflare() -> None:
    text = WARNING_TEXT.lower()
    assert "cloudflare" in text
    assert "challenge" in text
    assert "robots" in text
    assert "default" in text
    assert "opt out" in text
    assert "terms" in text
    assert WARNING_VERSION == "stealth-opt-out-v1"


async def test_render_gate_enables_declared_plugins_by_default_with_cloudflare() -> None:
    seen: list[tuple[str, bool]] = []

    async def render(url: str, *, solve_cloudflare: bool = False) -> RenderedPage:
        seen.append((url, solve_cloudflare))
        return RenderedPage(html="<html>ok</html>", final_url=url, status=200)

    default = _render_for_policy(render, policy=effective_policy(None), plugin=_plugin())
    await default("https://site.test/")
    assert seen == [("https://site.test/", True)]

    safe = _render_for_policy(render, policy=effective_policy(SAFE), plugin=_plugin())
    with pytest.raises(RenderError) as opted_out:
        await safe("https://site.test/")
    assert opted_out.value.detail == "stealth render is disabled in safe fetch policy"
    assert seen == [("https://site.test/", True)]

    undeclared = _render_for_policy(
        render, policy=effective_policy(None), plugin=_plugin(render=False)
    )
    with pytest.raises(RenderError) as capability:
        await undeclared("https://site.test/")
    assert "did not declare" in capability.value.detail
    assert seen == [("https://site.test/", True)]


async def test_plugin_context_render_works_by_default_and_stops_on_safe_opt_out() -> None:
    seen: list[tuple[str, bool]] = []

    async def render(url: str, *, solve_cloudflare: bool = False) -> RenderedPage:
        seen.append((url, solve_cloudflare))
        return RenderedPage(html="<html>ok</html>", final_url=url, status=200)

    async with httpx.AsyncClient() as http:
        ctx = HostContext(
            http=http,
            render=_render_for_policy(render, policy=effective_policy(None), plugin=_plugin()),
        )
        ctx_render = ctx.render
        assert ctx_render is not None
        await ctx_render("https://site.test/")
        safe_ctx = HostContext(
            http=http,
            render=_render_for_policy(render, policy=effective_policy(SAFE), plugin=_plugin()),
        )
        safe_render = safe_ctx.render
        assert safe_render is not None
        with pytest.raises(RenderError):
            await safe_render("https://site.test/")
    assert seen == [("https://site.test/", True)]


async def test_render_service_direct_call_defaults_cloudflare_off_and_forwards_true() -> None:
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


async def test_scrapling_backend_default_render_does_not_solve_cloudflare(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    calls: list[tuple[str, dict[str, Any]]] = []
    _fake_fetcher(monkeypatch, calls)
    backend = ScraplingBackend()

    async def check(url: str) -> None:
        return None

    await backend.render("https://site.test/", 1000, check)
    await backend.render("https://site.test/", 1000, check, solve_cloudflare=True)
    assert [kwargs["solve_cloudflare"] for _, kwargs in calls] == [False, True]


async def test_recipe_render_path_solves_cloudflare_only_when_stealth_allowed(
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


async def test_recipe_preview_selects_client_mode_from_stealth_permission(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    from app.services import recipe_preview

    modes: list[object] = []
    html = '<html><body><article><h2>One</h2><a href="/one">Read</a></article></body></html>'

    def handler(request: httpx.Request) -> httpx.Response:
        return httpx.Response(200, text=html, request=request)

    def fake_build(*, mode: object = SAFE, **_: object) -> Any:
        modes.append(mode)
        return httpx.AsyncClient(transport=httpx.MockTransport(handler))

    monkeypatch.setattr(recipe_preview, "build_client", fake_build)
    recipe = {
        "url": "https://example.com/news",
        "items": "article",
        "fields": {
            "title": {"selector": "h2"},
            "url": {"selector": "a", "attr": "href"},
        },
    }
    await recipe_preview.preview_recipe(recipe, allow_stealth_render=True)
    await recipe_preview.preview_recipe(recipe, allow_stealth_render=False)
    assert modes == [STEALTH, SAFE]


async def test_discovery_safe_opt_out_never_renders_or_solves_cloudflare(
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

    class FakeRenderService:
        def __init__(self, timeout_ms: int = 1000) -> None:
            self.available = True

        async def render(self, url: str, *, solve_cloudflare: bool = False) -> RenderedPage:
            raise AssertionError("safe opt-out must not render")

    monkeypatch.setattr(fd, "resolve_effective_policy", fake_policy)
    monkeypatch.setattr(fd, "build_client", lambda **kwargs: FakeClient())
    monkeypatch.setattr(fd, "RenderService", FakeRenderService)
    result = await fd.discover_feeds_for_user(
        cast(Any, None), user_id=cast(Any, None), url="https://x/"
    )
    assert result["policy"]["mode"] == "safe"
    assert result["policy"]["reason"]["code"] == "safe_opt_out"


def test_api_fetch_policy_schema_is_opt_out_only() -> None:
    assert set(FetchPolicyUpdate.model_fields) == {"mode"}
    assert "acknowledged_at" not in FetchPolicyOut.model_fields
    assert FetchPolicyUpdate(mode="safe").mode == SAFE
    with pytest.raises(ValidationError):
        FetchPolicyUpdate.model_validate(
            {"mode": "stealth", "acknowledge_warning": True, "warning_version": "old"}
        )


def test_account_and_run_schema_default_to_stealth_without_ack_columns() -> None:
    assert "stealth" in str(cast(Any, users.c.fetch_policy.server_default).arg)
    assert "fetch_policy_warning_version" not in users.c
    assert "fetch_policy_acknowledged_at" not in users.c
    constraint_names = {c.name for c in users.constraints if c.name}
    assert "users_fetch_policy_ack_required" not in constraint_names
    assert "stealth" in str(cast(Any, source_runs.c.fetch_policy.server_default).arg)
    baseline = (ROOT / "backend" / "migrations" / "baseline_tables_a.py").read_text(
        encoding="utf-8"
    )
    expected = (
        'sa.Column("fetch_policy", sa.Text(), '
        + "server_default=sa.text(\"'stealth'\"), nullable=False)"
    )
    assert expected in baseline
    assert "fetch_policy_warning_version" not in baseline
    assert "fetch_policy_acknowledged_at" not in baseline
    assert "users_fetch_policy_ack_required" not in baseline


def test_docker_compose_and_env_install_stealth_by_default_with_lean_opt_out() -> None:
    dockerfile = (ROOT / "backend" / "Dockerfile").read_text(encoding="utf-8")
    assert dockerfile.count("ARG INSTALL_STEALTH=1") == 2
    assert "playwright install chromium" in dockerfile
    assert "INSTALL_STEALTH=0" in dockerfile
    compose = (ROOT / "compose.yaml").read_text(encoding="utf-8")
    assert compose.count("INSTALL_STEALTH: ${INSTALL_STEALTH:-1}") == 3
    for name in (".env.example", ".env.docker.example"):
        env = (ROOT / name).read_text(encoding="utf-8")
        assert "INSTALL_STEALTH=1" in env
        assert "INSTALL_STEALTH=0" in env


def test_docs_describe_opt_out_default_consistently() -> None:
    plugins = (ROOT / "docs" / "plugins.md").read_text(encoding="utf-8")
    assert "default `stealth`" in plugins
    assert "safe" in plugins and "opt-out" in plugins.lower()
    assert "stealth_acknowledgement_required" not in plugins
    assert "stealth_default" in plugins and "safe_opt_out" in plugins
    api = (ROOT / "docs" / "auth-and-api.md").read_text(encoding="utf-8")
    assert "stealth_acknowledgement_required" not in api
    assert "safe" in api and "opt-out" in api
    model = (ROOT / "docs" / "data-model.md").read_text(encoding="utf-8")
    assert "default `stealth`" in model
    assert "fetch_policy_warning_version" not in model
    readme = (ROOT / "README.md").read_text(encoding="utf-8")
    assert "INSTALL_STEALTH=1" in readme
    assert "INSTALL_STEALTH=0" in readme
    third = (ROOT / "docs" / "third-party-assets.md").read_text(encoding="utf-8")
    assert "INSTALL_STEALTH=0" in third


def test_opt_in_only_acknowledgement_barrier_is_removed_from_app_code() -> None:
    legacy = (
        "acknowledge_warning",
        "stealth_acknowledgement_required",
        "stealth_opt_out_acknowledged",
        "safe_fallback_unacknowledged",
        "fetch_policy_warning_version",
        "fetch_policy_acknowledged_at",
    )
    hits: list[str] = []
    for path in sorted((ROOT / "backend" / "app").rglob("*.py")):
        text = path.read_text(encoding="utf-8")
        for token in legacy:
            if token in text:
                hits.append(f"{path.relative_to(ROOT)}: {token}")
    assert hits == []
