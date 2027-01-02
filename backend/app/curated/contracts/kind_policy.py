"""One typed kind-policy registry: every kind row declares how facts, editor, facets and UI read it.

The rows live in `kind_policy.json` beside this module: a new kind is a data row, never a core or
frontend kind table. Unknown or declared kinds absent from the rows use the fallback row, so they
still build facts, group into a rundown row, draw through the generic facets and render generically.
"""

from __future__ import annotations

import json
import re
from functools import cache
from pathlib import Path
from typing import Annotated, Literal

from pydantic import Field

from .common import CuratedModel
from .form_names import Form

TABLE = Path(__file__).with_name("kind_policy.json")

KindPattern = r"^[a-z][a-z0-9_]*$"
_KIND_WORD = re.compile(KindPattern)
type KindWord = Annotated[str, Field(min_length=1, pattern=KindPattern)]
type LengthUnit = Literal["watch", "listen"]
type FacetAdapter = Literal[
    "article", "event", "video", "audio", "release", "status_event", "generic"
]
type RendererName = Literal["article", "video", "photo", "release", "status_event"]
type AspectSide = Annotated[int, Field(gt=0)]


class KindWords(CuratedModel):
    """The reader-facing word and whether source tags may select this kind."""

    label: str = Field(min_length=1)
    selectable: bool = True


class KindEditor(CuratedModel):
    """How the editor and facts treat one kind."""

    feature: bool
    reading: bool
    coming_up: bool = False
    length_unit: LengthUnit = "watch"


class KindFacets(CuratedModel):
    """The facet adapter a type reads and its default picture aspect."""

    adapter: FacetAdapter
    aspect: tuple[AspectSide, AspectSide] | None = None


class KindRow(CuratedModel):
    """One registry row: the five policy answers plus the envelope and form edges."""

    kind: KindWord
    words: KindWords
    editor: KindEditor
    rundown_group: str | None = Field(default=None, min_length=1)
    facets: KindFacets
    renderer: RendererName
    form: Form | None = None
    envelope: bool = True


class KindTable(CuratedModel):
    """The registry document: one fallback row and one row per kind."""

    schema_version: Literal[1]
    fallback: KindRow
    kinds: tuple[KindRow, ...] = Field(min_length=1)


@cache
def _loaded(path: Path) -> KindTable:
    return KindTable.model_validate(json.loads(path.read_text(encoding="utf-8")))


def table(path: Path | None = None) -> KindTable:
    """The registry table at `path`, or the committed one."""
    return _loaded(Path(path) if path is not None else TABLE)


def rows(path: Path | None = None) -> tuple[KindRow, ...]:
    """The kind rows, in file order."""
    return table(path).kinds


def fallback(path: Path | None = None) -> KindRow:
    """The generic fallback row for an unknown or undeclared kind."""
    return table(path).fallback


def _key(word: str) -> str:
    return word.split("@", 1)[0]


def kind_word(value: object) -> str | None:
    """A kind word string, or None when the value is not one."""
    return value if isinstance(value, str) and _KIND_WORD.fullmatch(value) else None


def row_for(kind: str, path: Path | None = None) -> KindRow | None:
    """The row for this kind or type word, or None when the registry has none."""
    key = _key(kind)
    return next((row for row in rows(path) if row.kind == key), None)


def rule_for(kind: str, path: Path | None = None) -> KindRow:
    """The row for this kind, else the generic fallback row."""
    return row_for(kind, path) or fallback(path)


def kind_for_type(type_word: str, path: Path | None = None) -> str:
    """The facts kind a stored envelope type builds; unknown types take the fallback kind."""
    row = row_for(type_word, path)
    return row.kind if row is not None and row.envelope else fallback(path).kind


def label_for(kind: str, path: Path | None = None) -> str:
    """The reader-facing word: the row's label, else the old capitalised fallback."""
    row = row_for(kind, path)
    if row is not None:
        return row.words.label
    word = _key(kind)
    return word[:1].upper() + word[1:] if word else word


def kind_words(path: Path | None = None) -> frozenset[str]:
    """The selector vocabulary: rows whose words are selectable."""
    return frozenset(row.kind for row in rows(path) if row.words.selectable)


def coming_up_kinds(path: Path | None = None) -> tuple[str, ...]:
    """The kinds announced in the end panel instead of a rundown row."""
    return tuple(row.kind for row in rows(path) if row.editor.coming_up)


def form_for_kind(kind: str | None, path: Path | None = None) -> Form | None:
    """The source form a kind states, else None so the heuristics own the form."""
    if kind is None:
        return None
    return rule_for(kind, path).form


def renderer_for(kind: str, path: Path | None = None) -> RendererName:
    """The default renderer name for this kind."""
    return rule_for(kind, path).renderer


def fallback_renderer(path: Path | None = None) -> RendererName:
    """The renderer name an unknown type falls back to."""
    return fallback(path).renderer


def aspect_for(type_word: str, path: Path | None = None) -> tuple[int, int] | None:
    """The default picture aspect this type word declares, when it declares one."""
    return rule_for(type_word, path).facets.aspect


def is_reading(kind: str, path: Path | None = None) -> bool:
    return rule_for(kind, path).editor.reading


def is_feature(kind: str, path: Path | None = None) -> bool:
    return rule_for(kind, path).editor.feature


def is_coming_up(kind: str, path: Path | None = None) -> bool:
    return rule_for(kind, path).editor.coming_up


KIND_WORDS = kind_words()

__all__ = [
    "KIND_WORDS",
    "TABLE",
    "KindEditor",
    "KindFacets",
    "KindRow",
    "KindTable",
    "KindWords",
    "aspect_for",
    "coming_up_kinds",
    "fallback",
    "fallback_renderer",
    "form_for_kind",
    "is_coming_up",
    "is_feature",
    "is_reading",
    "kind_for_type",
    "kind_word",
    "kind_words",
    "label_for",
    "renderer_for",
    "row_for",
    "rows",
    "rule_for",
    "table",
]
