"""The typed shape of the file-backed link-row vocabulary.

The file names words, not a source: the labels a page prints as controls, the separators
that join them, and the file extensions that make a lone token an address. A new source
extends the JSON; no module learns its name.
"""

from __future__ import annotations

from pydantic import Field

from .common import CuratedModel


class ChromeLabels(CuratedModel):
    """What a row of page furniture is made of, and how long it may be."""

    separators: tuple[str, ...] = Field(min_length=1)
    labels: tuple[str, ...] = Field(min_length=1)
    path_extensions: tuple[str, ...] = Field(min_length=1)
    max_labels: int = Field(ge=2, description="The most parts one row may join.")
    max_label_words: int = Field(ge=1, description="The most words one part of a row may hold.")
    max_row_chars: int = Field(gt=0, description="The longest row, in characters.")
    note: str = Field(
        default="",
        description=(
            "How the table was measured: which days, and which rows they printed. It carries "
            "no decision, so the reader of a row never reads it."
        ),
    )
