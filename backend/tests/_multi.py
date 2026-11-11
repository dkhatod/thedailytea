"""Two or more items in one day: the fixtures a multi-item edition needs."""

from __future__ import annotations

from typing import Any

#: Enough of the lead to fill the 16-page ceiling on A4, so the next item is held by the budget.
FILLING_BLOCKS = 170


def item(ident: str, *, blocks: int = 4, title: str | None = None) -> dict[str, Any]:
    return {
        "id": f"item-{ident}",
        "title": title or f"Story {ident}",
        "source": "The Harbour Gazette",
        "byline": "A. Correspondent",
        "deck": "",
        "kind": "article",
        "url": f"https://example.invalid/{ident}",
        "body": [
            {"kind": "paragraph", "text": f"Paragraph {n} of {ident}. " * 12} for n in range(blocks)
        ],
        "image": None,
    }


def day(*items: dict[str, Any]) -> dict[str, Any]:
    return {"schema": 1, "name": "multi", "blurb": "", "sections": [], "items": list(items)}


def filling_lead(ident: str = "big") -> dict[str, Any]:
    """A lead that fills the ceiling on its own: everything after it is held by the budget."""
    return item(ident, blocks=FILLING_BLOCKS)
