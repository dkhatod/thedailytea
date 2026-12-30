"""The shapes the sources endpoints parse and print (TASK-DK0332).

A **layer**, not a feature: every request body this API accepts and every response body it returns
for sources, tags and source settings, in one module. `sources.py` is the layer above — it decides,
validates and calls the services — and it had grown past its 700-line ceiling because the shapes
lived in it.

A model here states the contract the OpenAPI document publishes; it holds no rule. A rule lives in
`services/sources` (what a source may be) or in the route that must answer 4xx (which sources a
caller may touch).
"""

from __future__ import annotations

import datetime as dt
import uuid
from typing import Annotated, Any

from pydantic import BaseModel, ConfigDict, Field, StringConstraints

from app.api.v1.quality_shapes import SourceQualityOut
from app.services.source_channels import CHANNELS_MAX

# A secret is a token or password, not a document.
SECRET_MAX = 4096


class SourceOut(BaseModel):
    id: uuid.UUID
    alias: str
    name: str
    plugin_id: str
    # Every tag on the source, including the paper's own markers (`substack`).
    tags: list[str]
    # The channels the reader set. A section routes by these; markers are not here.
    channels: list[str]
    feed_url: str | None
    # unknown | ok | degraded | failed (docs/plugins.md §6)
    health: str
    last_run_status: str | None
    last_run_error: str | None
    # The run's own short note about the error (e.g. "http 400"). Never content
    # (docs/plugins.md §13); it is what lets the card name the evidence.
    last_run_error_detail: str | None
    last_run_at: dt.datetime | None
    # The last run that worked (ok or partial), whatever the latest run was.
    last_success_at: dt.datetime | None
    # Entries the latest run produced. 0 with a health of ok means the source read
    # fine and had nothing to give: no full articles, or a quiet plugin day.
    last_run_items: int | None


class FetchNowResponse(BaseModel):
    # False: the worker has not finished yet; the fetch carries on in the background.
    finished: bool
    source: SourceOut


class AddSubstackRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    handle_or_url: str = Field(min_length=1, max_length=512)
    # Omitted: the user's default paper (created if they have none).
    paper_id: uuid.UUID | None = None
    # Omitted: the name is taken from the address. A catalog entry sends its own.
    name: str | None = Field(default=None, min_length=1, max_length=100)
    # Fetch it once before keeping it, so a link nothing can read is refused. A
    # catalog entry is known to work and skips the wait.
    verify: bool = True
    # Omitted or empty: the source starts as `substack`. Given: the reader's
    # own channels, kept beside the paper's `substack` marker.
    tags: list[str] | None = Field(default=None, max_length=CHANNELS_MAX)


class AddFeedRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    url: str = Field(min_length=1, max_length=2048)
    paper_id: uuid.UUID | None = None
    # Fetch it once before keeping it, so a link nothing can read is refused.
    verify: bool = True
    # Omitted or empty: the source starts as `feed`. Given: the reader's own
    # channels replace that default.
    tags: list[str] | None = Field(default=None, max_length=CHANNELS_MAX)


class AddPluginRequest(BaseModel):
    """A plugin source whose identity is a config document (all_events: its city)."""

    model_config = ConfigDict(extra="forbid")

    plugin_id: str = Field(min_length=1, max_length=100)
    config: dict[str, Any]
    paper_id: uuid.UUID | None = None
    # Omitted: the alias is derived from the name.
    alias: str | None = Field(default=None, min_length=1, max_length=32)
    # There is no address to take it from, so the caller names the source.
    name: str = Field(min_length=1, max_length=100)
    # Fetch it once before keeping it, so a city nothing can read is refused.
    verify: bool = True
    # Omitted or empty: the source starts under the plugin's id. Given: the
    # reader's own channels replace that default.
    tags: list[str] | None = Field(default=None, max_length=CHANNELS_MAX)


class AddRecipeRequest(BaseModel):
    """Install a saved recipe as a normal `web_recipe` source."""

    model_config = ConfigDict(extra="forbid")

    recipe_id: uuid.UUID
    paper_id: uuid.UUID | None = None
    # Omitted: the source takes the recipe's name.
    name: str | None = Field(default=None, min_length=1, max_length=100)
    verify: bool = True
    tags: list[str] | None = Field(default=None, max_length=CHANNELS_MAX)


class AddSourceResponse(BaseModel):
    """A source that was just followed, by any of the three add routes.

    One response shape for a feed, a Substack and a configured plugin source:
    they differ in what they need (`feed_url` is None for a plugin source) and
    in how they are checked, not in what the caller gets back.
    """

    source_id: uuid.UUID
    paper_id: uuid.UUID
    alias: str
    name: str
    # None for a configured plugin source: its address is not a feed.
    feed_url: str | None
    # False when the user already followed this publication (it is reused).
    created: bool
    # True when the paper already followed it and nothing changed. A removed source
    # that is followed again reuses its row (`created` is False) but is not this.
    already_following: bool
    # True when a first fetch read it fine. False when it was not checked (a catalog
    # entry, an unchanged follow) or the worker had not finished in time.
    checked: bool = False


class SecretStatus(BaseModel):
    # Whether a value is stored. The value itself is never returned.
    set: bool


class SourceSettingsOut(BaseModel):
    id: uuid.UUID
    name: str
    plugin_id: str
    # Every tag, and the reader's channels among them.
    tags: list[str]
    channels: list[str]
    # unknown | ok | degraded | failed (docs/plugins.md §6)
    health: str
    quality: SourceQualityOut
    # The plugin's config.schema.json: drives the form and the JSON editor.
    config_schema: dict[str, Any]
    # The non-secret config.
    config: dict[str, Any]
    secrets: dict[str, SecretStatus]


class UpdateSettingsRequest(BaseModel):
    """`config` replaces the whole non-secret config. In `secrets`, a string
    sets a value, `null` clears it, and a name left out keeps what is stored."""

    model_config = ConfigDict(extra="forbid")

    config: dict[str, Any]
    secrets: dict[str, Annotated[str, StringConstraints(max_length=SECRET_MAX)] | None] = Field(
        default_factory=dict
    )


class SourceTagsOut(BaseModel):
    source_id: uuid.UUID
    # A channel is a tag on the source; a section routes by the same word.
    channels: list[str]


class SetTagsRequest(BaseModel):
    """A source's channels, as the reader names them. Replaces the whole list."""

    model_config = ConfigDict(extra="forbid")

    tags: list[Annotated[str, StringConstraints(max_length=200)]] = Field(default_factory=list)


class LibrarySourceOut(BaseModel):
    """One Library row: account facts plus this paper's own choices."""

    id: uuid.UUID
    name: str
    alias: str | None
    in_paper: bool
    desk: str | None
    treatment: str | None
    muted: bool
    kinds: list[str]
    tags: list[str]
    health: str
    failing: bool
    quiet: bool
    changed: bool


class LibraryCountOut(BaseModel):
    key: str | None
    count: int


class LibrarySummaryOut(BaseModel):
    total: int
    in_paper: int
    changed: int
    failing: int
    quiet: int
    by_desk: list[LibraryCountOut]
    by_kind: list[LibraryCountOut]


class LibraryPageOut(BaseModel):
    items: list[LibrarySourceOut]
    total: int
    next_name: str | None
    next_id: uuid.UUID | None
    summary: LibrarySummaryOut | None = None


class PaperSourceChange(BaseModel):
    """A paper's choice on one source. A key left out keeps its stored value."""

    model_config = ConfigDict(extra="forbid")

    desk: Annotated[str | None, Field(max_length=128)] | None = None
    treatment: str | None = None
    muted: bool | None = None


class PaperSourceOut(BaseModel):
    source_id: uuid.UUID
    paper_id: uuid.UUID
    alias: str
    desk: str | None
    treatment: str | None
    muted: bool


class MemoryOut(BaseModel):
    """Counts over this paper's recent editions and this reader's opens."""

    placed: int
    opened: int
    editions: int
