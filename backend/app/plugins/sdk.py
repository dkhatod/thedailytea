"""Plugin SDK — the entire contract a plugin is allowed to see (docs/plugins.md).

A plugin is a folder with a manifest and an `async fetch(ctx, config)` entry
point. Everything in this module is what a plugin may touch; everything not
here is a boundary violation (AGENTS.md invariant, enforced by import-linter).

Two rules shape this file:

1. **No database handle anywhere in the types.** `FetchContext` exposes
   exactly `http`, `render`, `state`, `log`, `now`. `backend/tests/test_plugins_sdk.py`
   asserts the member set, so adding a member without the ADR fails the
   suite (ADR-0036 added `render`).
2. **No imports from other app layers.** The import-linter contract
   "Plugins import only the plugin SDK" forbids `app.plugins` from importing
   `app.config`, `app.db`, services, repositories and the rest. This module
   must stay self-contained.
"""

from __future__ import annotations

from collections.abc import Awaitable, Callable, Mapping
from dataclasses import dataclass
from datetime import datetime
from typing import Literal, Protocol, TypedDict

import httpx

# The SDK contract version this package implements. A manifest's `sdk` range
# is checked against it at load time (step 6). 1.1.0: `render` member added
# (ADR-0036); the `>=1.0,<2.0` range still matches. 1.2.0: `app.plugins.feedparse`
# (shared feed parsing) joined the SDK, additively (docs/adr/0043). 1.3.0:
# `feedparse.with_body_html` (rebuild an item from a fuller copy, docs/adr/0044).
# 1.4.0: the `refused` kind (a host that answered and refused, docs/adr/0061),
# additively: it is one more value in the closed set, not a new member.
# 1.5.0: `scrape` joined `FetchContext`, with the typed recipe page. The host
# owns the scraper; recipes and plugins never import Scrapling (ADR-0069).
SDK_VERSION = "1.5.0"

# §6: the closed set of typed errors every ingest records.
FailureKind = Literal[
    "timeout",
    "unreachable",
    "refused",
    "not_found",
    "parse_error",
    "auth_required",
    "rate_limited",
    "plugin_crash",
    "schema_violation",
]

_FAILURE_KINDS: tuple[str, ...] = (
    "timeout",
    "unreachable",
    "refused",
    "not_found",
    "parse_error",
    "auth_required",
    "rate_limited",
    "plugin_crash",
    "schema_violation",
)


def failure_kinds() -> frozenset[str]:
    """The closed set of typed failure kinds (§6)."""
    return frozenset(_FAILURE_KINDS)


@dataclass(frozen=True)
class TypedFailure:
    """A typed error a fetch returns when it cannot produce items.

    `detail` is a short technical summary (e.g. "connection refused"), never
    item content — §13 forbids content logging.
    """

    kind: FailureKind
    detail: str = ""

    def __post_init__(self) -> None:
        if self.kind not in _FAILURE_KINDS:
            raise AssertionError(f"unknown failure kind: {self.kind!r}")


class Item(TypedDict):
    """The open item envelope (§3).

    The envelope is closed; `payload` is free-form JSON owned by the type.
    First-party types are a typed union in the OpenAPI schema; unknown types
    from dropped-in plugins render through the generic fallback.
    """

    type: str
    schema_version: int
    external_id: str
    title: str
    url: str
    published_at: datetime | None
    payload: dict[str, object]


# §2: a fetch result is a list of items or a typed failure.
FetchResult = list[Item] | TypedFailure


@dataclass(frozen=True)
class RenderedPage:
    """The result of a stealth render (ADR-0036). No network access here.

    `html` is the fully rendered document; parsing is the plugin's job
    (stdlib, or the same plain conversion the feed path uses).
    """

    html: str
    final_url: str
    status: int


@dataclass(frozen=True)
class ScrapeField:
    """One field in a declarative scrape recipe.

    `selector` is CSS. `attr` is shorthand for `::attr(name)`; leave it out to
    take the node's text, or use a Scrapling pseudo-element in `selector`.
    `required` false means a missing field is an empty string, not a dropped
    item.
    """

    selector: str
    attr: str | None = None
    html: bool = False
    required: bool = True

    def css(self) -> str:
        value = self.selector.strip()
        if self.attr and "::" not in value:
            return f"{value}::attr({self.attr})"
        if not self.html and "::" not in value:
            return f"{value}::text"
        return value


@dataclass(frozen=True)
class ScrapeRecipe:
    """A URL plus the selectors that turn its listing into fields (ADR-0069).

    The host resolves it. `mode` chooses the guarded HTTP client or the stealth
    render capability; it never gives a recipe its own network policy.
    """

    url: str
    items: str
    fields: Mapping[str, ScrapeField]
    mode: Literal["http", "render"] = "http"
    limit: int = 50


@dataclass(frozen=True)
class ScrapedItem:
    """The fields one item selector matched. Values are text or HTML."""

    fields: Mapping[str, str]


@dataclass(frozen=True)
class ScrapedPage:
    """A resolved recipe, before the plugin turns it into item envelopes."""

    url: str
    status: int
    items: tuple[ScrapedItem, ...]


class FetchContext(Protocol):
    """What a plugin sees at fetch time (§2). No database access.

    The host supplies an implementation; the Protocol is the contract.
    `now` is a callable so the host can pin time in tests.
    """

    http: httpx.AsyncClient  # the shared fetch layer; the only route to the network
    render: Callable[[str], Awaitable[RenderedPage]]  # stealth render; worker-only (ADR-0036)
    scrape: Callable[[ScrapeRecipe], Awaitable[ScrapedPage]]  # host-owned selectors (ADR-0069)
    state: dict[str, object]  # per-source values persisted between runs (ETag, cursor)
    log: Callable[..., None]  # (level, message, ...) — structured, host-side
    now: Callable[[], datetime]  # injectable clock


@dataclass(frozen=True)
class PluginManifest:
    """A parsed `plugin.toml` (§1). Validation happens in step 6."""

    id: str
    name: str
    version: str
    sdk: str  # version range the plugin targets, e.g. ">=1.0,<2.0"
    produces: tuple[str, ...]  # "type@schema_version" pairs
    data_class: Literal["public", "personal"] = "public"  # reserved
    timeout_s: int = 30  # capped by the instance; reserved
    config_schema: dict[str, object] | None = None  # parsed config.schema.json, if present
    # An outside account the host signs the plugin in with (ADR-0111). The host
    # hands the plugin `access_token` in its config for one fetch; it never sees
    # the refresh token or the app's secret.
    auth_provider: str | None = None
