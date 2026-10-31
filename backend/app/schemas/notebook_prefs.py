"""Closed, complete notebook appearance payload; device layout is not accepted."""

import uuid
from dataclasses import asdict
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field, StrictBool

from app.core.notebook_prefs import NotebookPrefs


class NotebookPrefsPayload(BaseModel):
    model_config = ConfigDict(extra="forbid")
    theme: Literal["light", "sepia", "night"]
    accent: Literal["default", "blue", "sage", "plum"]
    font: Literal["serif", "sans", "mono"]
    size: int = Field(strict=True, ge=15, le=25)
    width: Literal["focused", "full"]
    density: Literal["comfortable", "compact"]
    source_mode: StrictBool

    def to_prefs(self) -> NotebookPrefs:
        return NotebookPrefs(**self.model_dump())

    @classmethod
    def from_prefs(cls, prefs: NotebookPrefs) -> "NotebookPrefsPayload":
        return cls(**asdict(prefs))


class NotebookPrefsResponse(BaseModel):
    user_id: uuid.UUID
    saved: bool
    preferences: NotebookPrefsPayload
