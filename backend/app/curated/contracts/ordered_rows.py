"""The ordered rows a source states: one title and an optional stated duration.

The minimum honest ordered material: only the fields a row procedure prints. A
source states its rows in its own order; a row with no duration states none.
"""

from __future__ import annotations

from typing import Annotated

from pydantic import Field, model_validator

from .common import CuratedModel


class OrderedRow(CuratedModel):
    """One stated row of ordered material, in the source's own order."""

    title: str = Field(min_length=1)
    duration_s: Annotated[int, Field(gt=0)] | None = None

    @model_validator(mode="after")
    def _title_is_words(self) -> OrderedRow:
        if not self.title.strip():
            raise ValueError("an ordered row states a title")
        return self


__all__ = ["OrderedRow"]
