"""The opener page a feature earns when the run has no rest wall."""

from __future__ import annotations

from ..section_types import Section

OPENER = "opener"


def opener_page(section: Section) -> Section | None:
    """The next article's own head on a page of its own (owner decision 17).

    The whole head MOVES here: the article keeps its body and prints no head again, so every
    word on the page is the article's own and prints once. The block is the one the article
    already built (`article-head`, or a story's plate head), never a second vocabulary.
    """
    if not section.head or not section.features:
        return None
    return Section(
        name=OPENER,
        section_id=OPENER,
        items=(),
        head=tuple(section.head),
        # The feature keeps its claim: the running head names its section and the length of
        # the article the page opens, exactly as a body page of that article would.
        features=tuple(section.features),
        starts_page=True,
        air=True,
        stream=False,
        desk_id=section.desk_id,
    )
