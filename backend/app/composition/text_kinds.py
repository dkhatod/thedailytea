"""Which blocks carry text, and the text an item prints when it is measured.

This is the **reading** half of the measure step, not the measuring: `measure.py` decides how tall a
row is for a role and a column, and this module decides which strings a row is made of. The two
change for different reasons — a new block kind arrives from ingestion, a new role arrives from the
design — and `measure.py` had grown past its 700-line ceiling carrying both (`TASK-DK0332`).

`item_text` is measurement only: what it returns is never printed. Two other modules reach
`item_blocks`/`item_text` through `app.composition.layout`, which re-exports them, so the move is
invisible to them.
"""

from __future__ import annotations

from collections.abc import Mapping

#: The block kinds whose own `text` a measure counts. A `list` is counted by its entries instead.
TEXT_BLOCKS = frozenset({"paragraph", "heading", "quote", "code"})


def item_blocks(payload: Mapping[str, object]) -> tuple[Mapping[str, object], ...]:
    """Return the original body sequence: placement indices are body indices.

    Invalid blocks still occupy a slot so a later valid block cannot shift into
    a previous block's range. The renderer ignores them too.
    """
    body = payload.get("body")
    if not isinstance(body, list):
        return ()
    return tuple(block if isinstance(block, Mapping) else {} for block in body)


def item_text(title: str | None, payload: Mapping[str, object]) -> str:
    """The text an item prints, for measurement only (§12: never rewritten)."""
    parts = [title] if title else []
    for block in item_blocks(payload):
        text = block.get("text")
        entries = block.get("items")
        if block.get("kind") in TEXT_BLOCKS and isinstance(text, str):
            parts.append(text)
        elif block.get("kind") == "list" and isinstance(entries, list):
            parts.extend(entry for entry in entries if isinstance(entry, str))
    return "\n".join(parts)
