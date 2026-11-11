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

from collections.abc import MutableMapping
from typing import Any, Final

from app.composition.intent.segments import KIND_SECTION

__all__ = ["SUBHEAD_KIND", "is_subhead"]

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
