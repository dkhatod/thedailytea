"""Wire shapes for source-provider capabilities, preview and name search."""

from __future__ import annotations

from datetime import datetime
from typing import Any, Literal

from pydantic import BaseModel, ConfigDict, Field, field_validator

SearchMode = Literal["name", "query"]
SearchRequires = Literal["none", "api_key", "connected_account"]
SetupInput = Literal["name", "words", "handle_or_link", "url", "city", "connect"]
AuthRequirementKind = Literal["optional_key", "required_key", "account_login"]
AuthKind = Literal["none", "optional_key", "required_key", "account_login"]
AuthAction = Literal["save_key", "connect_account"]
PreviewKind = Literal["url", "name"]
PreviewState = Literal[
    "ok",
    "empty",
    "no_results",
    "no_feed",
    "ambiguous",
    "multiple_feeds",
    "not_found",
    "forbidden",
    "private",
    "auth_required",
    "rate_limited",
    "timeout",
    "unreachable",
    "refused",
    "parse_error",
    "plugin_crash",
    "schema_violation",
    "unsupported",
]


class NameSearchCapabilityOut(BaseModel):
    mode: SearchMode
    requires: SearchRequires = "none"


class PreviewCapabilityOut(BaseModel):
    name: bool = False
    url: bool = False


class SourceAuthRequirementOut(BaseModel):
    """One typed auth requirement derived from the schema and auth declaration."""

    kind: AuthRequirementKind
    config_keys: list[str] = Field(default_factory=list)
    label: str
    benefit: str
    required: bool
    secret: bool
    help: str
    action: AuthAction
    provider: str | None = None


class SourceCapabilityOut(BaseModel):
    """One manifest-derived provider capability descriptor."""

    url_extract: bool = False
    connect: bool = False
    setup_input: SetupInput | None = None
    identity_keys: list[str] = Field(default_factory=list)
    name_search: NameSearchCapabilityOut | None = None
    preview: PreviewCapabilityOut = Field(default_factory=PreviewCapabilityOut)
    render: bool = False
    auth_kind: AuthKind = "none"
    auth_requirements: list[SourceAuthRequirementOut] = Field(default_factory=list)


class SourcePreviewRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    input: str = Field(min_length=1, max_length=2048)
    plugin_id: str | None = Field(default=None, min_length=1, max_length=100)
    limit: int = Field(default=5, ge=1, le=10)

    @field_validator("input")
    @classmethod
    def _clean_input(cls, value: str) -> str:
        normalized = value.strip()
        if not normalized:
            raise ValueError("input is empty")
        if "\x00" in normalized:
            raise ValueError("input contains a NUL byte")
        return normalized


class PreviewItemOut(BaseModel):
    title: str
    url: str | None = None
    summary: str | None = None
    published_at: datetime | None = None
    image_url: str | None = None


class SearchMatchOut(BaseModel):
    id: str
    plugin_id: str
    display_name: str
    source_name: str
    config: dict[str, Any]
    avatar_url: str | None = None
    url: str | None = None


class PreviewReason(BaseModel):
    kind: Literal["source_preview"] = "source_preview"
    code: str
    params: dict[str, Any] = Field(default_factory=dict)


class SourcePreviewOut(BaseModel):
    kind: PreviewKind
    state: PreviewState
    input: str
    plugin_id: str | None = None
    display_name: str | None = None
    capability: SourceCapabilityOut | None = None
    detected_provider: str | None = None
    canonical_url: str | None = None
    feed_urls: list[str] = Field(default_factory=list)
    source_name: str | None = None
    config: dict[str, Any] | None = None
    title: str | None = None
    items: list[PreviewItemOut] = Field(default_factory=list)
    item_count: int = 0
    available: bool = False
    matches: list[SearchMatchOut] = Field(default_factory=list)
    reason: PreviewReason
