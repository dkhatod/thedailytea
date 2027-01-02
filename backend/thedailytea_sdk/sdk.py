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
from dataclasses import dataclass, field
from datetime import datetime
from typing import Literal, Protocol, TypedDict, get_args

import httpx

from thedailytea_sdk.sdk_facts import (
    BEHAVIOURS,
    FACT_CAPABILITIES,
    FACT_CAPABILITY_ORDER,
    FACTS_CONTRACT_VERSION,
    DeclaredFactsFact,
    MakesFact,
    MetricFact,
    OrderedRowFact,
    PictureBlockFact,
    ProcedureBlockFact,
    ProseBlockFact,
    ScoreFact,
    SectionEventFact,
)

__all__ = [
    "BEHAVIOURS",
    "FACTS_CONTRACT_VERSION",
    "FACT_CAPABILITIES",
    "FACT_CAPABILITY_ORDER",
    "REFUSED_401_DETAIL",
    "SDK_VERSION",
    "AuthAction",
    "AuthRequirement",
    "AuthRequirementKind",
    "DeclaredFactsFact",
    "FailureKind",
    "FetchContext",
    "FetchResult",
    "FollowedArtist",
    "Item",
    "MakesFact",
    "MetricFact",
    "NameSearchCapability",
    "OrderedRowFact",
    "PictureBlockFact",
    "PluginCredit",
    "PluginManifest",
    "PreviewCapability",
    "PreviewKind",
    "ProcedureBlockFact",
    "ProseBlockFact",
    "ProviderCapabilities",
    "RenderedPage",
    "ScoreFact",
    "ScrapeField",
    "ScrapeRecipe",
    "ScrapedItem",
    "ScrapedPage",
    "SearchCandidate",
    "SearchMode",
    "SearchQuery",
    "SearchRequires",
    "SectionEventFact",
    "SetupInput",
    "TypedFailure",
    "UrlMatch",
    "failure_kinds",
]

# The SDK contract version this package implements. A manifest's `sdk` range
# is checked against it at load time. Version history: docs/plugins.md §2.
SDK_VERSION = "1.8.0"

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

REFUSED_401_DETAIL = "http 401: token refused"

_FAILURE_KINDS: tuple[str, ...] = tuple(str(kind) for kind in get_args(FailureKind))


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
    follows: tuple[FollowedArtist, ...]


@dataclass(frozen=True)
class FollowedArtist:
    mbid: str
    name: str
    disambiguation: str = ""


SearchMode = Literal["name", "query"]
SearchRequires = Literal["none", "api_key", "connected_account"]
AuthRequirementKind = Literal["optional_key", "required_key", "account_login"]
AuthAction = Literal["save_key", "connect_account"]
SetupInput = Literal["name", "words", "handle_or_link", "url", "city", "connect"]
PreviewKind = Literal["url", "name"]


@dataclass(frozen=True)
class NameSearchCapability:
    """A provider's typed name-search capability."""

    mode: SearchMode
    requires: SearchRequires = "none"


@dataclass(frozen=True)
class PreviewCapability:
    """Whether the host can preview a name query or a URL before adding."""

    name: bool = False
    url: bool = False


@dataclass(frozen=True)
class AuthRequirement:
    """Typed setup/auth metadata a source-preparation UI can render generically."""

    kind: AuthRequirementKind
    config_keys: tuple[str, ...]
    label: str
    benefit: str
    required: bool
    secret: bool
    help: str
    action: AuthAction
    provider: str | None = None


@dataclass(frozen=True)
class ProviderCapabilities:
    """Manifest-declared source-provider capabilities (docs/plugins.md §4)."""

    url_extract: bool = False
    setup_input: SetupInput | None = None
    name_search: NameSearchCapability | None = None
    preview: PreviewCapability = field(default_factory=PreviewCapability)
    render: bool = False


@dataclass(frozen=True)
class SearchQuery:
    """One typed provider-name query handed to a plugin's search entry."""

    text: str
    limit: int
    credentials: Mapping[str, str] = field(default_factory=dict)


class SearchCandidate(TypedDict):
    """One provider identity a plugin search returns for safe prefill."""

    id: str
    display_name: str
    source_name: str
    config: dict[str, object]
    avatar_url: str | None
    url: str | None


@dataclass(frozen=True)
class UrlMatch:
    """A plugin's pure URL/handle detection result; no network was used."""

    config: dict[str, object]
    source_name: str
    canonical_url: str | None = None
    title: str | None = None
    feed_urls: tuple[str, ...] = ()


@dataclass(frozen=True)
class PluginCredit:
    """Optional credit a source plugin asks the host to print with its material.

    Source-plugin metadata, opt-in and default-off: a manifest without a `[credit]`
    table states none. `url` is an absolute http(s) address; absent falls back to
    text-only rendering.
    """

    text: str
    url: str | None = None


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
    # An outside account the host signs the plugin in with (ADR-0118). The host
    # hands the plugin `access_token` in its config for one fetch; it never sees
    # the refresh token or the app's secret.
    auth_provider: str | None = None
    auth_label: str | None = None
    auth_benefit: str | None = None
    auth_help: str | None = None
    credit: PluginCredit | None = None
    capabilities: ProviderCapabilities = field(default_factory=ProviderCapabilities)
    consume_follows: bool = False
    facts_contract: str | None = None
    facts_capabilities: tuple[str, ...] = ()
    behaviours: tuple[str, ...] = ()
