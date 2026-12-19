"""Whether a desk's own sections already print a suite item."""

from __future__ import annotations

from collections.abc import Sequence

from .exhibit import Exhibit
from .section_types import Section


def prints_as_feature(sections: Sequence[Section], exhibit: Exhibit) -> bool:
    """Whether the desk already printed one of the suite's items as its own section.

    The desk flow's sections include a feature section, a notice and a drawn page form
    (feature/wall): a page form carries its items on the parts of its one page block, not on
    `section.features`, so reading only the section's feature tuple let the exhibit reprint a
    suite item the desk's wall or feature page had already drawn (once.twice).
    """
    ids = set(exhibit.item_ids)
    for section in sections:
        if ids.intersection(section.features):
            return True
        # A page form (feature/wall) is one block item whose parts carry the items it drew;
        # the pour cannot take one part out of it, so the exhibit leaves that page alone.
        for item in section.items:
            if item.item_id is None and any(
                getattr(part, "item_id", None) in ids for part in item.parts
            ):
                return True
    return False
