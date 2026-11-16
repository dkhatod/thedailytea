"""The styles the engine composes with, and the loader that reads them.

A style ships as fragments, one per concern, because one document is over the file
ceiling: a designer reads and edits one concern at a time. This package holds the
directories (`magazine/…json`) and the loader that merges and validates them, so
a test and the engine load a style the same way.

Merging is a top-level key update in `STYLE_PARTS` order: no fragment restates a
key of another, and a restatement would be a silent overwrite, so the order is
written down here rather than discovered.
"""

from __future__ import annotations

import copy
import json
from functools import cache
from pathlib import Path
from typing import Any

from ..contracts.style import Style

#: Where the styles live: one directory per style, one fragment per concern.
STYLES = Path(__file__).parent

#: A style ships as these fragments, merged in this order.
STYLE_PARTS = ("paper", "blocks", "rules", "words")


@cache
def _style_document(name: str) -> dict[str, Any]:
    """The named style's fragments merged, as the cache keeps it."""
    document: dict[str, Any] = {}
    for part in STYLE_PARTS:
        document.update(json.loads((STYLES / name / f"{part}.json").read_text()))
    return document


def style_document(name: str = "magazine") -> dict[str, Any]:
    """The named style as plain data, for a caller that breaks one field.

    A caller gets its own copy: this is the one style cache that holds plain mutable data, and
    a caller that edits it (a test breaking one field on purpose) would edit it for every
    caller after — a suite that passes alone and fails in a shuffled order (round 7).
    """
    return copy.deepcopy(_style_document(name))


@cache
def load_style(name: str = "magazine") -> Style:
    """The named style, merged from its fragments and validated against the contract.

    The model is frozen (`contracts.common.CuratedModel`), so sharing one validated style is
    safe: no caller can edit it.
    """
    return Style.model_validate(_style_document(name))
