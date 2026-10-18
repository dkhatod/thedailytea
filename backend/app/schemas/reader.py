"""The reader's settings on the wire (ADR-0014).

The closed sets are `Literal`s here and CHECKs in the database, so a bad value is
rejected at the edge and cannot be stored by any other path either.
"""

from __future__ import annotations

from typing import Literal

from pydantic import BaseModel, Field

from app.repositories.reader import ReaderPrefs


class ReaderPrefsPayload(BaseModel):
    pace: Literal["paper", "magazine"]
    pages: Literal[1, 2]
    text_size_px: float = Field(ge=14, le=26)
    turn: Literal["none", "slide"]
    motion: Literal["auto", "reduce"]

    def to_prefs(self) -> ReaderPrefs:
        return ReaderPrefs(
            pace=self.pace,
            pages=int(self.pages),
            text_size_px=float(self.text_size_px),
            turn=self.turn,
            motion=self.motion,
        )

    @classmethod
    def from_prefs(cls, prefs: ReaderPrefs) -> ReaderPrefsPayload:
        return cls(
            pace=prefs.pace,  # type: ignore[arg-type]
            pages=prefs.pages,  # type: ignore[arg-type]
            text_size_px=prefs.text_size_px,
            turn=prefs.turn,  # type: ignore[arg-type]
            motion=prefs.motion,  # type: ignore[arg-type]
        )
