"""Response shapes for the read-only why decision ledger."""

from __future__ import annotations

from datetime import date, datetime
from typing import Literal

from pydantic import BaseModel, Field


class WhyGap(BaseModel):
    """One stated limit of the ledger entry, as a closed code and its params."""

    scope: Literal["edition", "style", "source", "item", "reason"]
    code: str
    params: dict[str, object] = Field(default_factory=dict)


class WhyReason(BaseModel):
    """One stored `{kind, code, params}` reason in the paper's words, or its typed gap."""

    kind: str | None = None
    code: str | None = None
    params: dict[str, object] = Field(default_factory=dict)
    sentence: str | None = None
    control: str | None = None
    control_owner: Literal["reader", "author", "unstated"] = "unstated"
    gaps: list[WhyGap] = Field(default_factory=list)


class WhyFact(BaseModel):
    """One named fact about a source, with the party that stated it and whether Tea verified it."""

    owner: Literal["reader", "publisher", "tea"]
    field: str
    value: object
    verified: bool


class WhySource(BaseModel):
    """The source a story printed from, as the frozen snapshot recorded it."""

    alias: str | None = None
    label: str | None = None
    source_id: str | None = None
    facts: list[WhyFact] = Field(default_factory=list)


class WhyItem(BaseModel):
    """One printed story's stored reasons, source facts and gaps."""

    item_id: str | None
    item_version_id: str | None
    section_key: str
    position: int
    title: str | None
    url: str | None
    source: WhySource | None = None
    reasons: list[WhyReason] = Field(default_factory=list)
    gaps: list[WhyGap] = Field(default_factory=list)


class WhyControl(BaseModel):
    """One control the stored reasons name, and whether a reader or a style author owns it."""

    control: str
    owner: Literal["reader", "author"]
    codes: list[str] = Field(default_factory=list)


class WhyOption(BaseModel):
    """One choice the installed style offers the reader."""

    option_id: str
    default: object
    values: list[object] = Field(default_factory=list)
    sentence: str


class WhyRules(BaseModel):
    """The concise read-only rules explanation: controls that fired and options on offer."""

    controls: list[WhyControl] = Field(default_factory=list)
    options: list[WhyOption] = Field(default_factory=list)


class WhyStyle(BaseModel):
    """Which style words resolved, and what the frozen metadata says about that match."""

    engine: str | None = None
    name: str | None = None
    version: str | None = None
    pack: dict[str, object] | None = None
    words_basis: Literal["frozen_style", "other_style_words", "unstated"] = "unstated"


class WhyLedger(BaseModel):
    """The decision ledger built from stored reasons and frozen metadata."""

    style: WhyStyle
    rules: WhyRules
    items: list[WhyItem] = Field(default_factory=list)
    gaps: list[WhyGap] = Field(default_factory=list)


class EditionWhyResponse(WhyLedger):
    """One frozen edition's read-only decision ledger."""

    edition_id: str
    profile_id: str
    number: int
    local_date: date
    composed_at: datetime
    status: str
