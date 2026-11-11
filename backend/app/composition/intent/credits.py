"""What a picture's credit is: one predicate, two rules, no second shape test.

A short line under a picture that names a photographer, a wire or a licence is that
picture's credit. Two rules need to know it and must agree: `subheads` (it moves an opener
past a credit and records a page-break separation) and `trailer` (a credit inside a closing
run is **not** closing furniture — removing it withholds an attribution, which the north
star forbids by name). The predicate lives here because it needs neither module and both
import it (ADR-0085, TASK-DK0329).

Whether the *source* stated it is a separate question, and the answer travels with the row:
a stated caption is a fact; a shape-only credit is recorded as unverified by the rule that
uses it (ADR-0084 rule 4).
"""

from __future__ import annotations

import re
from collections.abc import Mapping
from typing import Any, Final

__all__ = ["CREDIT_MAX_CHARS", "credit_of", "credit_shaped"]

#: A caption names its picture in one line. Long enough for a photographer, a wire and a
#: licence; short enough that a paragraph is never mistaken for one.
CREDIT_MAX_CHARS: Final = 80

#: A credit's own words, when the shape alone is ambiguous ("Photo:" can open a paragraph).
_CREDIT_WORDS: Final = re.compile(
    r"(\bphoto\b|\bcredit\b|\bgetty\b|\bap\b|\breuters\b|\billustration\b|\bgraphic\b)",
    re.IGNORECASE,
)

#: The fields a source could use to say "this block is my picture's caption". Reading them is
#: not inventing them: the paper's parser writes none today (`kind`, `text`, `url` only), so
#: every credit on disk is a shape — and says so. A new field is a seam (ADR-0084).
_STATED: Final[tuple[str, ...]] = ("caption", "credit", "figcaption")

#: The source kinds a credit may arrive as: a bare paragraph, or a real heading.
_MARKABLE: Final[frozenset[str]] = frozenset({"paragraph", "heading"})


def credit_shaped(text: str) -> bool:
    """A caption's words: a pipe, a wire, a licence, and short enough to be one line."""
    return len(text) <= CREDIT_MAX_CHARS and (" | " in text or bool(_CREDIT_WORDS.search(text)))


def credit_of(row: Mapping[str, Any], above: Mapping[str, Any] | None) -> dict[str, Any] | None:
    """What this row is as a picture's credit: `{"stated": bool, "params": {...}}`, or None.

    Bound to the block above it: a short line under a picture is that picture's credit, and
    a line with no picture above it is not — whatever its shape. Whether the source stated it
    is the second answer, and the caller records the difference.
    """
    if above is None or str(above.get("kind") or "") != "image":
        return None
    if str(row.get("kind") or "") not in _MARKABLE:
        return None
    stated = any(row.get(key) for key in _STATED)
    text = str(row.get("text") or "").strip()
    if not stated and not credit_shaped(text):
        return None
    params = {"block": row.get("block"), "under": above.get("block"), "chars": len(text)}
    return {"stated": stated, "params": params}
