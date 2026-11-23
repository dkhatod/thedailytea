"""The page frame left in a fetched body, and the floor for what survives (Chrome4).

A run of labels is the page's menu; a rail heading and its shelf belong to the page;
and a body that was mostly frame is a short entry, never a dropped item. Single-line
and list signals live in `frame_signals`; this module only decides runs and the floor.
"""

from __future__ import annotations

from collections.abc import Sequence

from app.curated.contracts.common import Reason

from .body_chrome import SENTENCE_END
from .frame_signals import (
    RUN_MIN,
    SHELF_MAX_WORDS,
    carries_control,
    credit_only,
    joined_rail,
    label,
    widget_join,
)

#: A body with fewer readable words than this, after the page's frame was removed, is not
#: a page: it prints as a short entry (owner, 23 November 2026). The floor is one number
#: in one place, so dropping such an item later is one line at the caller.
FLOOR_WORDS = 40


def frame_run(texts: Sequence[str]) -> list[tuple[int, int]]:
    """The maximal runs of paragraph cells that are the page's menu, as `[start, end)`.

    A run needs `RUN_MIN` cells and one of them must carry a control: a run of the
    writer's one-word lines is not a menu, and a menu is never one label alone.
    """
    runs: list[tuple[int, int]] = []
    start: int | None = None
    for index, text in enumerate([*texts, ""]):
        cell = bool(text) and (label(text) or widget_join(text))
        if cell and start is None:
            start = index
            continue
        if cell:
            continue
        if start is not None:
            if index - start >= RUN_MIN and any(carries_control(one) for one in texts[start:index]):
                runs.append((start, index))
            start = None
    return runs


def shelf_block(text: str, kind: str) -> bool:
    """Whether a block after a rail heading is its shelf, not the article resuming.

    A shelf is a list, a label, a credit or a welded widget; it ends where the writer's
    prose resumes (a real paragraph, or a long line that ends a sentence).
    """
    flat = " ".join(text.split())
    if kind in ("list", "image"):
        return True
    if not flat:
        return False
    if len(flat.split()) > SHELF_MAX_WORDS:
        return False
    return (
        label(flat)
        or widget_join(flat)
        or credit_only(flat)
        or joined_rail(flat)
        or not flat.rstrip().endswith(SENTENCE_END)
    )


def unrecoverable(*, kept_words: int, removed_blocks: int, removed_words: int = 0) -> Reason | None:
    """Why a cleaned body is a short entry rather than a page, or `None` when it is one.

    The one rule for the owner's floor (23 November 2026): when cleaning removed the
    page's frame and fewer than `FLOOR_WORDS` words of prose survive, the item still
    prints — headline, source, the surviving sentence, "read it at <source>" — and never
    as a full page or a reading-minutes length. The reason is structured so a reader
    panel can say why it is short. Dropping such an item later is one line at the caller:
    `if unrecoverable(...): continue`.
    """
    if removed_blocks < 1:
        return None
    if kept_words >= FLOOR_WORDS:
        return None
    if removed_words <= kept_words:
        # A short article that lost one label still holds more than it lost: it is a
        # brief, not a body the page's frame filled.
        return None
    return Reason(
        kind="facts",
        code="body.unrecoverable",
        params={"kept_words": kept_words, "removed_blocks": removed_blocks},
    )
