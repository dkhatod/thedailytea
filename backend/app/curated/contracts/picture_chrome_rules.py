"""The typed shape of the file-backed source-chrome rules.

The file names URL, alt and pixel facts, never a plugin, a form or a department. This module
holds no table: a new source arrives as a JSON row, not as Python in the picture desk.
"""

from __future__ import annotations

from typing import Literal

from .common import CuratedModel
from .picture_facts import PictureRefusal

type ChromeField = Literal[
    "url",
    "url_host",
    "url_path",
    "file_name",
    "alt",
    "near_min_px",
    "strip_ratio",
    "square",
    "data_uri",
    "missing",
    "contrast",
    "max_px",
]

type ChromeMatch = Literal[
    "contains",
    "segment",
    "regex",
    "regex_alt",
    "author_portrait",
    "below",
    "above",
    "at_least",
    "true",
    "unreadable",
]


class PictureChromeRule(CuratedModel):
    """One row: what to look at, how to match it, and the one code it refuses with."""

    id: str
    field: ChromeField
    match: ChromeMatch
    values: tuple[str | float, ...] = ()
    #: `maker_in_alt`, `square`, or the id of another rule. All must hold.
    requires: tuple[str, ...] = ()
    refusal: PictureRefusal


class PictureChromeRules(CuratedModel):
    """The rules in file order. The first match wins; order is a decision, not a detail."""

    rules: tuple[PictureChromeRule, ...]
