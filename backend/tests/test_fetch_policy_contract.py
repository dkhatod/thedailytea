"""Policy, capability gating and non-mutating discovery contracts (fast, no DB)."""

from __future__ import annotations

import types
from datetime import UTC, datetime
from pathlib import Path
from typing import Any, cast

import httpx
import pytest

from app.fetch import build_client
from app.fetch.policy import SAFE, STEALTH, WARNING_VERSION, effective_policy
from app.fetch.render import RenderError
from app.plugins.manifest import ManifestError, load_manifest
from app.plugins.sdk import PluginManifest, ProviderCapabilities
from app.services.feed_discovery import InvalidDiscoveryUrlError, discover_feeds
from app.services.fetch_policy import decision_for_source, state_from_row
from app.services.ingest import _client_for_policy, _render_for_policy
from app.services.source_capabilities import capabilities_from_manifest

PUBLIC = "93.184.215.14"
RSS = b"""<rss version="2.0"><channel><title>T</title>
<item><title>One</title><link>https://site.test/1</link><guid>1</guid>
<description>Full body for one.</description></item>
<item><title>Two</title><link>https://site.test/2</link><guid>2</guid>
<description>Full body for two.</description></item></channel></rss>"""


def _resolver(table: dict[str, list[str]]):
    async def resolve(host: str, port: int) -> list[str]:
        return table.get(host, [PUBLIC])

    return resolve


def test_state_from_row_defaults_to_safe() -> None:
    state = state_from_row({})
    assert state.mode == SAFE
    assert state.reason["kind"] == "fetch_policy"
    assert state.reason["code"] == "safe_default"
    assert state.warning_version == WARNING_VERSION
    assert state.acknowledged_at is None


def test_state_from_row_hides_unacknowledged_stealth() -> None:
    state = state_from_row(
        {
            "fetch_policy": "stealth",
            "fetch_policy_warning_version": WARNING_VERSION,
            "fetch_policy_acknowledged_at": None,
        }
    )
    assert state.mode == SAFE
    assert state.reason["code"] == "safe_fallback_unacknowledged"


def test_state_from_row_shows_acknowledged_stealth() -> None:
    when = datetime(2026, 12, 25, tzinfo=UTC)
    state = state_from_row(
        {
            "fetch_policy": "stealth",
            "fetch_policy_warning_version": WARNING_VERSION,
            "fetch_policy_acknowledged_at": when,
        }
    )
    assert state.mode == STEALTH
    assert state.acknowledged_at == when
    assert state.reason["code"] == "stealth_opt_out_acknowledged"


def test_decision_for_source_reads_owner_policy_only() -> None:
    source = types.SimpleNamespace()
    assert decision_for_source(source).mode == SAFE
    source_stealth = types.SimpleNamespace(
        fetch_policy="stealth",
        fetch_policy_warning_version=WARNING_VERSION,
        fetch_policy_acknowledged_at=datetime.now(UTC),
    )
    assert decision_for_source(source_stealth).mode == STEALTH


def test_manifest_capabilities_are_closed_and_optional() -> None:
    loaded = load_manifest(
        Path(__file__).resolve().parents[2] / "plugins" / "all_events" / "plugin.toml"
    )
    assert loaded.capabilities.render is True
    assert capabilities_from_manifest({"capabilities": {"render": True}}).render is True


def test_manifest_unknown_capability_is_rejected(tmp_path: Path) -> None:
    path = tmp_path / "plugin.toml"
    path.write_text(
        'id = "x"\nname = "X"\nversion = "1"\nsdk = ">=1.0,<2.0"\n'
        'produces = ["article@1"]\n[capabilities]\nteleport = true\n',
        encoding="utf-8",
    )
    with pytest.raises(ManifestError) as exc:
        load_manifest(path)
    assert exc.value.kind == "bad_capabilities"


async def test_render_capability_requires_policy_and_declaration() -> None:
    async def render(url: str):
        raise AssertionError("must not be called")

    manifest = PluginManifest(
        id="demo",
        name="Demo",
        version="1",
        sdk=">=1.0,<2.0",
        produces=("article@1",),
        capabilities=ProviderCapabilities(render=True),
    )
    plugin = types.SimpleNamespace(manifest=manifest)
    safe_render = _render_for_policy(
        render, policy=effective_policy(None), plugin=cast(Any, plugin)
    )
    with pytest.raises(RenderError) as safe_error:
        await safe_render("https://site.test/")
    assert safe_error.value.detail == "stealth render requires explicit opt-out"

    undeclared = types.SimpleNamespace(
        manifest=PluginManifest(
            id="demo",
            name="Demo",
            version="1",
            sdk=">=1.0,<2.0",
            produces=("article@1",),
        )
    )
    stealth = effective_policy(STEALTH, WARNING_VERSION, datetime.now(UTC))
    undeclared_render = _render_for_policy(render, policy=stealth, plugin=cast(Any, undeclared))
    with pytest.raises(RenderError) as cap_error:
        await undeclared_render("https://site.test/")
    assert "did not declare" in cap_error.value.detail


async def test_stealth_policy_client_rebuild_bypasses_robots() -> None:
    paths: list[str] = []

    def handler(request: httpx.Request) -> httpx.Response:
        paths.append(request.url.path)
        return httpx.Response(200, text="ok")

    resolver = _resolver({"site.test": [PUBLIC]})
    async with build_client(
        inner=httpx.MockTransport(handler), resolver=resolver, mode=SAFE
    ) as safe:
        stealth, owns = _client_for_policy(
            safe, effective_policy(STEALTH, WARNING_VERSION, datetime.now(UTC))
        )
        try:
            assert owns is True
            response = await stealth.get("https://site.test/private")
        finally:
            if owns:
                await stealth.aclose()
    assert response.status_code == 200
    assert paths == ["/private"]


async def test_discovery_safe_reads_declared_links_without_common_path_probes() -> None:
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

    async with build_client(
        inner=httpx.MockTransport(handler), resolver=_resolver({"site.test": [PUBLIC]}), mode=SAFE
    ) as http:
        result = await discover_feeds(http, url="site.test", mode=SAFE)
    assert result["policy"]["mode"] == "safe"
    assert [c["url"] for c in result["candidates"]] == ["https://site.test/feed.xml"]
    candidate = result["candidates"][0]
    assert candidate["item_count"] == 2
    assert [s["title"] for s in candidate["sample_items"]] == ["One", "Two"]
    assert candidate["reason"]["code"] == "declared_feed_link"
    assert "/rss" not in paths


async def test_discovery_stealth_probes_common_paths_and_drops_empty_feeds() -> None:
    paths: list[str] = []

    def handler(request: httpx.Request) -> httpx.Response:
        paths.append(request.url.path)
        if request.url.path == "/rss":
            return httpx.Response(200, content=RSS)
        if request.url.path == "/":
            return httpx.Response(200, text="<html>no links</html>")
        return httpx.Response(404)

    async with build_client(
        inner=httpx.MockTransport(handler),
        resolver=_resolver({"site.test": [PUBLIC]}),
        mode=STEALTH,
    ) as http:
        result = await discover_feeds(http, url="https://site.test/", mode=STEALTH)
    assert [c["url"] for c in result["candidates"]] == ["https://site.test/rss"]
    assert result["candidates"][0]["discovered_by"] == "common_path"
    assert "/robots.txt" not in paths
    assert "/feed" in paths


async def test_discovery_safe_respects_robots_refusal() -> None:
    paths: list[str] = []

    def handler(request: httpx.Request) -> httpx.Response:
        paths.append(request.url.path)
        if request.url.path == "/robots.txt":
            return httpx.Response(200, text="User-agent: *\nDisallow: /blocked\n")
        return httpx.Response(200, text="should not be reached")

    async with build_client(
        inner=httpx.MockTransport(handler), resolver=_resolver({"site.test": [PUBLIC]}), mode=SAFE
    ) as http:
        result = await discover_feeds(http, url="https://site.test/blocked", mode=SAFE)
    assert result["robots_refused"] is True
    assert result["candidates"] == []
    assert paths == ["/robots.txt"]


async def test_discovery_marks_a_root_document_that_is_a_feed() -> None:
    def handler(request: httpx.Request) -> httpx.Response:
        if request.url.path == "/robots.txt":
            return httpx.Response(404)
        if request.url.path == "/":
            return httpx.Response(200, content=RSS)
        return httpx.Response(404)

    async with build_client(
        inner=httpx.MockTransport(handler), resolver=_resolver({"site.test": [PUBLIC]}), mode=SAFE
    ) as http:
        result = await discover_feeds(http, url="https://site.test/", mode=SAFE)
    assert [c["url"] for c in result["candidates"]] == ["https://site.test/"]
    candidate = result["candidates"][0]
    assert candidate["discovered_by"] == "root_document"
    assert candidate["reason"] == {
        "kind": "discovery",
        "code": "root_is_feed",
        "params": {"format": "rss"},
    }


async def test_discovery_refuses_entity_declaring_sitemap() -> None:
    def handler(request: httpx.Request) -> httpx.Response:
        if request.url.path == "/robots.txt":
            return httpx.Response(404)
        if request.url.path == "/":
            return httpx.Response(
                200,
                text='<html><link rel="sitemap" href="/sitemap.xml"></html>',
                headers={"content-type": "text/html"},
            )
        if request.url.path == "/sitemap.xml":
            return httpx.Response(
                200,
                content=b'<!DOCTYPE urlset [<!ENTITY a "HELLO">]><urlset><loc>&a;</loc></urlset>',
            )
        return httpx.Response(404)

    async with build_client(
        inner=httpx.MockTransport(handler), resolver=_resolver({"site.test": [PUBLIC]}), mode=SAFE
    ) as http:
        result = await discover_feeds(http, url="https://site.test/", mode=SAFE)
    assert result["candidates"] == []


async def test_discovery_rejects_credentials_and_bad_scheme() -> None:
    async with httpx.AsyncClient() as http:
        with pytest.raises(InvalidDiscoveryUrlError):
            await discover_feeds(http, url="ftp://site.test/feed", mode=SAFE)
        with pytest.raises(InvalidDiscoveryUrlError):
            await discover_feeds(http, url="https://user:pass@site.test/feed", mode=SAFE)
