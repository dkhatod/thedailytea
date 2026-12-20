"""Whether the facts state that an item sells something (owner decision 24).

Split out of `editor/longread.py` (which sat at its recorded budget); the verdict is
memoised by the immutable item object and re-exported there for its callers.
"""

from __future__ import annotations

import weakref

from app.curated.contracts.facts import ItemFacts
from app.curated.contracts.form import judge_form

_COMMERCE: dict[int, tuple[weakref.ReferenceType[ItemFacts], bool]] = {}


def is_commerce(item: ItemFacts) -> bool:
    """Whether the facts state that this item sells something (owner decision 24)."""
    hit = _COMMERCE.get(id(item))
    if hit is not None and hit[0]() is item:
        return hit[1]
    answer = (
        judge_form(
            title=item.title,
            deck=item.deck,
            body=item.body,
            kind=item.kind,
        ).form
        == "commerce"
    )
    if len(_COMMERCE) >= 4096:
        _COMMERCE.clear()
    _COMMERCE[id(item)] = (weakref.ref(item), answer)
    return answer
