"""One pure reading of one item, computed once and kept with the item for the compose.

The editor prices every form and every lead of a day through the same bodies: on a real
reader's pool of 4,463 items one compose asked `legal_start` where a body's story starts
10,031,289 times and read the same paragraph's page chrome 10,051,748 times — 2,248 readings per
item, and the paper never printed (evidence/press-speed/compose-counts.txt). A reading of a body
is a fact about an immutable item version: nothing but the item decides it, so it is computed
once and kept.

The store is keyed by the item object itself, never by its id or version: two hand-made facts
that reuse an item id can never borrow each other's answer, an entry lives exactly as long as the
pool holds the item, and the store is bounded so a long-lived process forgets a pool it has left.
`contracts/form.py` keeps the same shape for one rule's answer; this is the general mechanism,
and its second consumer is the editor's chosen cut (`editor/cut.py`), keyed by the rule it read.
"""

from __future__ import annotations

from collections.abc import Callable, Hashable
from typing import Any

#: How many items one process remembers. A real reader's pool is 4,463 items; the next compose
#: builds new facts, so the store is emptied when it fills rather than grown without bound.
ITEMS_MAX = 8192

#: id(item) -> (the item, its answers). The item is held with its answers so a freed item's id
#: cannot be handed to another object, and so `is` is the whole identity test.
_STORE: dict[int, tuple[Any, dict[Hashable, Any]]] = {}


def once[T](item: Any, key: Hashable, compute: Callable[[], T]) -> T:
    """The answer `compute` gives for `item` under `key`, computed at most once.

    `key` must name everything besides the item that the reading depends on: a rule, a role, a
    reading speed. Two different keys are two different questions about the same body.
    """
    slot = _STORE.get(id(item))
    if slot is None or slot[0] is not item:
        if len(_STORE) >= ITEMS_MAX:
            _STORE.clear()
        slot = (item, {})
        _STORE[id(item)] = slot
    answers = slot[1]
    try:
        return answers[key]
    except KeyError:
        answer = compute()
        answers[key] = answer
        return answer
