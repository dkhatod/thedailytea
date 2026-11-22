"""The paper's tempo: after a run of notices, something else (plan §8.0, the owner's direction).

"Never two dense notice pages in a row." A run of notices that fills more than a page stops at
its first page break when a section of another kind waits next; that section prints, and what is
left of the run follows it. It is a pour rule on *sections*, never on items: the editor's order of
features does not change, only where one section's second page falls. It records a structured
reason on the page it stopped (`fit.tempo_yield`), so the paper can say why.
"""

from __future__ import annotations

from collections.abc import Sequence
from dataclasses import replace

from .columns import Item
from .notices import SECTION_NOTICES
from .section_types import Section

#: The page fit record a yielding run leaves (`Page.fit`).
TEMPO_YIELD = "fit.tempo_yield"


def waiting_after(section: Section, after: Sequence[Section]) -> int | None:
    """Where the section that waits behind a notice run stands in `after`, or None.

    A notice run is several consecutive notice sections. It yields only to a section of another
    kind that is not the rundown, which has to stay last (the end panel closes on it).
    """
    if section.section_id != SECTION_NOTICES:
        return None
    for index, following in enumerate(after):
        if following.desk_id != section.desk_id:
            return None
        if following.section_id == SECTION_NOTICES:
            continue
        return None if following.groups else index
    return None


def held_over(section: Section, items: Sequence[Item]) -> Section:
    """What is left of a section that yielded: its items, with no head and no new page."""
    return replace(
        section,
        items=tuple(items),
        head=(),
        features=(),
        label="",
        starts_page=False,
        stock=False,
    )
