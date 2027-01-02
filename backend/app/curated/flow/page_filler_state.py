"""The page filler's state seam: what it drew, and an unspent copy for another pour."""

from __future__ import annotations

from collections.abc import Sequence
from dataclasses import replace
from typing import TYPE_CHECKING, Any, cast

from .column_items import src_key

if TYPE_CHECKING:
    from .block_parts import Part
    from .compose_page import PageFiller
    from .section_types import Section


def note_drawn(filler: PageFiller, parts: Sequence[Part]) -> None:
    """Note the pictures a cell draws, and the files this filler itself added to the edition."""
    for part in parts:
        if part.type == "picture" and part.src:
            key = src_key(part.src)
            if key not in filler.drawn:
                filler._added_drawn.add(key)
            filler.drawn.add(key)


def fresh_sections(sections: Sequence[Section]) -> list[Section]:
    """A copy of sections whose page fillers start unspent for another pour.

    The picture registry is recovered as the edition's pre-pour claims: every file the
    sections claim, less every file their page fillers drew themselves. That keeps the
    cover and retained sections' stills claimed while making the earlier pour's page stills
    candidates again. The copies of one call share one new registry for the new pour, so a
    picture still appears once in the edition.
    """
    from .compose_page import PageFiller
    from .crown import CrownedFiller

    fillers = [section.pages for section in sections if isinstance(section.pages, PageFiller)]
    drawn: set[str] = set()
    for filler in fillers:
        drawn.update(filler.drawn)
    for filler in fillers:
        drawn.difference_update(filler._added_drawn)
    copied: list[Section] = []
    for section in sections:
        pages = section.pages
        if isinstance(pages, PageFiller):
            if isinstance(pages, CrownedFiller):
                fresh: PageFiller = replace(
                    pages,
                    drawn=drawn,
                    still_refused=[],
                    fill_lines={},
                    light=False,
                    crowned=[],
                    companions=[],
                    crowns=dict(pages.crowns),
                )
            else:
                fresh = replace(pages, drawn=drawn, still_refused=[], fill_lines={}, light=False)
            copied.append(replace(section, pages=fresh))
        elif pages is not None:
            copied.append(replace(section, pages=replace(cast(Any, pages))))
        else:
            copied.append(section)
    return copied
