"""The opener page a feature earns when the run has no rest wall."""

from __future__ import annotations

from ..block_parts import Part
from ..section_types import Section

OPENER = "opener"


def split_head(section: Section) -> tuple[tuple[Part, ...], tuple[Part, ...]]:
    mast = tuple(
        part
        for part in section.head
        if str(getattr(part, "group_id", "") or "").startswith("desk:")
    )
    own = tuple(part for part in section.head if part not in mast)
    return own, mast


def opener_page(section: Section) -> Section | None:
    if not section.head or not section.features:
        return None
    own, _mast = split_head(section)
    if not own:
        return None
    return Section(
        name=OPENER,
        section_id=OPENER,
        items=(),
        head=own,
        features=tuple(section.features),
        starts_page=True,
        air=True,
        stream=False,
        desk_id=section.desk_id,
    )
