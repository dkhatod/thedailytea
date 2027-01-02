"""Plugin SDK tests (docs/plugins.md §1-§3, §6; AGENTS.md plugin boundary).

The SDK is the entire contract a plugin is allowed to see: if a handle to the
database appears here, import-linter cannot stop a plugin from using it.
"""

from __future__ import annotations

import typing
from collections.abc import Awaitable, Callable
from dataclasses import FrozenInstanceError
from datetime import UTC, datetime

import httpx
import pytest

from thedailytea_sdk.sdk import (
    FailureKind,
    FetchContext,
    FetchResult,
    FollowedArtist,
    Item,
    PluginManifest,
    RenderedPage,
    ScrapedPage,
    ScrapeRecipe,
    TypedFailure,
    failure_kinds,
)

ENVELOPE: Item = {
    "type": "article",
    "schema_version": 1,
    "external_id": "1234",
    "title": "T",
    "url": "https://example.com/a",
    "published_at": datetime(2026, 10, 7, tzinfo=UTC),
    "payload": {},
}


EXPECTED_KEYS = {
    "type",
    "schema_version",
    "external_id",
    "title",
    "url",
    "published_at",
    "payload",
}


def test_item_envelope_is_the_doc_shape() -> None:
    """§3: the open envelope is exactly these seven keys, in no fixed order."""
    assert set(ENVELOPE) == EXPECTED_KEYS


def test_item_payload_is_open() -> None:
    """§3: payload is free-form JSON; only the envelope is closed."""
    item = ENVELOPE.copy()
    item["payload"] = {"body": "…", "n": 1}
    assert item["payload"]["n"] == 1


def test_failure_kinds_are_the_doc_kinds() -> None:
    """§6: every ingest records a typed error from this exact set."""
    assert failure_kinds() == {
        "timeout",
        "unreachable",
        "refused",
        "not_found",
        "parse_error",
        "auth_required",
        "rate_limited",
        "plugin_crash",
        "schema_violation",
    }


def test_typed_failure_is_frozen_and_kinded() -> None:
    failure = TypedFailure("unreachable", "connection refused")
    assert failure.kind == "unreachable"
    assert failure.detail == "connection refused"
    with pytest.raises(FrozenInstanceError):
        failure.kind = "timeout"  # type: ignore[unreachable]


def test_typed_failure_rejects_unknown_kind() -> None:
    # A kind outside the closed set; `cast` makes the deliberate violation
    # typeable so the runtime assertion is what is actually tested.
    with pytest.raises(AssertionError):
        TypedFailure(typing.cast(FailureKind, "explosion"), "")


def test_fetch_result_is_items_or_failure() -> None:
    ok: FetchResult = [Item(**ENVELOPE)]
    fail: FetchResult = TypedFailure("timeout")
    assert isinstance(ok, list)
    assert isinstance(fail, TypedFailure)


def test_context_protocol_has_exactly_seven_members() -> None:
    """§2: ctx provides http, render, scrape, state, log, now and read-only follows."""
    hints = typing.get_type_hints(FetchContext)
    assert set(hints) == {"http", "render", "scrape", "state", "log", "now", "follows"}


def test_context_members_have_no_database_type() -> None:
    """No member of ctx is a SQLAlchemy engine/session, directly or by name."""
    hints = typing.get_type_hints(FetchContext)
    assert isinstance(hints["http"], type)
    assert issubclass(hints["http"], httpx.AsyncClient)
    for name, hint in hints.items():
        assert "engine" not in str(hint).lower(), f"{name} looks like a DB handle"
        assert "session" not in str(hint).lower(), f"{name} looks like a DB handle"


def test_followed_artist_is_frozen_and_has_no_provider_payload() -> None:
    row = FollowedArtist(mbid="a74b1b7f-71a5-4011-9441-d0b5e4122711", name="Radiohead")
    assert row.disambiguation == ""
    with pytest.raises(FrozenInstanceError):
        typing.cast(typing.Any, row).name = "changed"


def test_context_now_is_an_injectable_clock() -> None:
    """now is a callable, not a property: the host can pin time in tests."""
    hints = typing.get_type_hints(FetchContext)
    assert typing.get_origin(hints["now"]) is Callable


class FakeCtx:
    """The minimal object a plugin can be handed; must satisfy the Protocol."""

    def __init__(self) -> None:
        self.http = httpx.AsyncClient()
        self.state: dict[str, object] = {"etag": "x"}
        self.log: Callable[..., None] = print
        self.now = lambda: datetime.now(UTC)
        self.render: Callable[[str], Awaitable[RenderedPage]] = self.render_factory()
        self.scrape = self.scrape_factory()
        self.follows: tuple[FollowedArtist, ...] = ()

    def scrape_factory(self) -> Callable[[ScrapeRecipe], Awaitable[ScrapedPage]]:
        async def scrape(recipe: ScrapeRecipe) -> ScrapedPage:
            return ScrapedPage(url=recipe.url, status=200, items=())

        return scrape

    def render_factory(self) -> Callable[[str], Awaitable[RenderedPage]]:
        async def render(url: str) -> RenderedPage:
            return RenderedPage(html="", final_url=url, status=200)

        return render

    def check(self, ctx: FetchContext) -> None:
        _ = ctx.state["etag"]


def test_protocol_accepts_duck_typed_context() -> None:
    FakeCtx().check(FakeCtx())


def test_manifest_defaults_match_plugin_toml() -> None:
    """§1: defaults are the documented ones; the rss manifest's values."""
    m = PluginManifest(
        id="rss",
        name="RSS / Atom feed",
        version="1.0.0",
        sdk=">=1.0,<2.0",
        produces=("article@1",),
    )
    assert m.data_class == "public"
    assert m.timeout_s == 30
    assert m.config_schema is None


def test_manifest_produces_is_immutable() -> None:
    m = PluginManifest(id="rss", name="n", version="1", sdk=">=1", produces=("a@1",))
    with pytest.raises(FrozenInstanceError):
        m.produces = ("b@1",)  # type: ignore[typeddict-item]
