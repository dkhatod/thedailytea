from __future__ import annotations

from typing import Literal
from uuid import UUID

from pydantic import BaseModel, ConfigDict, Field, field_validator, model_validator

from app.core.music_follows import ADDED_VIA_PATTERN, MAX_FOLLOWS, MAX_NAME, MBID_PATTERN
from app.core.music_import import MAX_IMPORT_CHARS, MAX_IMPORT_LINES


def _clean_text(value: str, *, allow_empty: bool) -> str:
    if len(value) > MAX_NAME:
        raise ValueError(f"text exceeds {MAX_NAME} characters")
    if any(ord(char) < 32 for char in value):
        raise ValueError("text contains control characters")
    if not allow_empty and not value.strip():
        raise ValueError("text is empty")
    return value


class MusicFollowInput(BaseModel):
    model_config = ConfigDict(extra="forbid")

    mbid: str = Field(pattern=MBID_PATTERN.pattern)
    name: str = Field(min_length=1, max_length=MAX_NAME)
    disambiguation: str = Field(default="", max_length=MAX_NAME)

    @field_validator("name")
    @classmethod
    def clean_name(cls, value: str) -> str:
        return _clean_text(value, allow_empty=False)

    @field_validator("disambiguation")
    @classmethod
    def clean_disambiguation(cls, value: str) -> str:
        return _clean_text(value, allow_empty=True)


class MusicFollowsInput(BaseModel):
    model_config = ConfigDict(extra="forbid")

    schema_version: Literal[1] = Field(alias="schema")
    artists: list[MusicFollowInput] = Field(max_length=MAX_FOLLOWS)

    @field_validator("schema_version", mode="before")
    @classmethod
    def strict_schema(cls, value: object) -> object:
        if type(value) is not int:
            raise ValueError("schema must be an integer")
        return value

    @model_validator(mode="after")
    def unique_mbids(self) -> MusicFollowsInput:
        mbids = [artist.mbid for artist in self.artists]
        if len(set(mbids)) != len(mbids):
            raise ValueError("duplicate artist mbid")
        return self


class MusicFollowOutput(BaseModel):
    model_config = ConfigDict(extra="forbid")

    mbid: str
    name: str
    disambiguation: str
    added_via: str = Field(pattern=ADDED_VIA_PATTERN.pattern)
    added_at: str


class MusicFollowsDocument(BaseModel):
    model_config = ConfigDict(extra="forbid")

    schema_version: Literal[1] = Field(alias="schema")
    artists: list[MusicFollowOutput]


class MusicFollowsResponse(BaseModel):
    user_id: UUID
    write_token: str
    saved: bool
    follows: MusicFollowsDocument


class MusicImportResolveRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    text: str = Field(min_length=1, max_length=MAX_IMPORT_CHARS)
    format: Literal["text", "csv"] = "text"


class MusicImportCandidate(BaseModel):
    mbid: str
    name: str
    disambiguation: str
    type: str | None = None
    country: str | None = None
    begin: str | None = None
    score: int | None = None


class MusicImportArtist(BaseModel):
    mbid: str
    name: str
    disambiguation: str


class MusicImportRow(BaseModel):
    line: int
    raw: str
    name: str
    mbid: str | None
    status: Literal["resolved", "needs_confirmation", "not_found", "invalid"]
    candidates: list[MusicImportCandidate] = Field(default_factory=list)
    artist: MusicImportArtist | None = None
    redirected_from: str | None = None
    reason: str | None = None


class MusicImportResolveResponse(BaseModel):
    rows: list[MusicImportRow]


class MusicImportCommitRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    mbids: list[str] = Field(min_length=1, max_length=MAX_IMPORT_LINES)

    @field_validator("mbids")
    @classmethod
    def canonical_mbids(cls, value: list[str]) -> list[str]:
        for mbid in value:
            if not MBID_PATTERN.fullmatch(mbid):
                raise ValueError("mbid is not canonical")
        return value
