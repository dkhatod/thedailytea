"""A numbered subhead inside a story is a subhead, not new material (TASK-DK0321).

`segments` already knows a section mark when it sees one: `_section_title` raises
`boundary.section` for the row that names a section of the *same* story (`4 —
Sacred margins` in `long-read`). The plan printed that row as a section opener, and
the surface drew it as one — 30px, sans, uppercase, tracked, in the accent — so the
paper said a second piece began where none does, in display type. The owner's words:
"so spread apart and hard to read, and it doesn't feel like a subheading with how
large it is."

One decision, one home. A section mark's row is a `heading` — the block kind the
paper already has for a subhead (`capability._TEXT_KINDS`, printed in the headline
face) — and it prints no opener. A piece of genuinely new material (`lede`,
`sponsor`, `closing`, `other`) keeps its opener; that is the distinction the reader
needs, and it is made here rather than by a renderer looking at the words.
"""

from __future__ import annotations

import re
from collections.abc import Mapping, MutableMapping, Sequence
from typing import Any, Final

from app.composition.intent.segments import KIND_SECTION

__all__ = ["SUBHEAD_KIND", "carries_opener", "is_subhead", "opener_block"]

#: The block kind a subhead prints as: a heading, never a paragraph.
SUBHEAD_KIND: Final[str] = "heading"

#: The source kinds a section mark may arrive as: a bare paragraph, or a real heading.
_MARKABLE: Final[frozenset[str]] = frozenset({"paragraph", "heading"})


def is_subhead(row: MutableMapping[str, Any], owner: Any) -> bool:
    """Is this row the section mark that opens a section of the story it sits in?

    True exactly when the row is the first block of a `section` piece. The row keeps
    its place in the reading flow and its block index for the ledger; it stops being
    handed to a renderer as the name of new material, and it states the kind the
    surface knows how to set as a subhead.
    """
    if getattr(owner, "kind", None) != KIND_SECTION:
        return False
    if row.get("block") != getattr(owner, "start", None):
        return False
    if str(row.get("kind") or "") not in _MARKABLE:
        return False
    row["kind"] = SUBHEAD_KIND
    return True


#: A caption names its picture in one line. Long enough for a photographer, a wire and a
#: licence; short enough that a paragraph is never mistaken for one.
_CREDIT_MAX_CHARS: Final = 80

#: A credit's own words, when the shape alone is ambiguous ("Photo:" can open a paragraph).
_CREDIT_WORDS: Final = re.compile(
    r"(\bphoto\b|\bcredit\b|\bgetty\b|\bap\b|\breuters\b|\billustration\b|\bgraphic\b)",
    re.IGNORECASE,
)


def _credit(row: Mapping[str, Any], above: Mapping[str, Any] | None) -> bool:
    """Is this row a picture's credit: the plate's words, not the run's?

    Bound to the block above it. A short line under a picture is that picture's credit
    — a caption row, a photographer, a wire — and it belongs there (TASK-DK0321).
    """
    if above is None or str(above.get("kind") or "") != "image":
        return False
    if str(row.get("kind") or "") not in _MARKABLE:
        return False
    text = str(row.get("text") or "").strip()
    if len(text) > _CREDIT_MAX_CHARS:
        return False
    return " | " in text or bool(_CREDIT_WORDS.search(text))


def opener_block(rows: Sequence[Mapping[str, Any]], owner: Any) -> Any:
    """The block that carries the opener naming the run `owner`.

    The run's first row carries it — unless that row is the credit of the picture above,
    because a credit belongs to its plate and an opener printed between them splits the
    association: the reader meets photograph, run label, then the photograph's own words.
    The opener lands on the first row of the run a reader reads *as* the run. A run that
    opens with its own credit keeps the credit as its first row and the opener with it.
    """
    start, end = getattr(owner, "start", 0), getattr(owner, "end", 0)
    for at, row in enumerate(rows):
        block = row.get("block")
        if not isinstance(block, int) or not start <= block < end:
            continue
        if not _credit(row, rows[at - 1] if at else None):
            return block
    return start


def carries_opener(rows: Sequence[Mapping[str, Any]], at: int, owner: Any) -> bool:
    """Does the row at `at` carry the opener for the run `owner`? One answer for the plan."""
    return rows[at].get("block") == opener_block(rows, owner)
