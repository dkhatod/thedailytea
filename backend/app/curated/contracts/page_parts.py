"""Boxed style parts a section prints on its own pages (ADR-0121, `flow/desk_parts.py`).

A `PlatePart` is one measured box a page composition pours. A `PagePart` is the same box
declared on a section row, so any section, subsection or custom section prints a part on the
pages its own items land on, with data alone. Its primitives name slots (`{entry.native}`);
the part binds to the page's own items that state them and never names a section in code.
"""

from __future__ import annotations

from pydantic import Field

from .block_language import Primitive
from .common import CuratedModel


class PlatePart(CuratedModel):
    """One measured box of a plate, and the style primitives it pours: FD1's own definition.

    `box` is the page-space rectangle per frame — `{"a4": [74, 104, 646, 14], "phone": ...}` —
    which is exactly the shape `evidence/foundation/showcases/atelier.json` states, so the
    owner's atelier comp becomes a style row without being redrawn. `primitives` are
    `contracts/block_language.py::Primitive` rows: the whole drawing vocabulary (`clip`,
    `filter`, `stroke_only`, `writing_mode`, `z`, `transform`), so a designer writes the page
    the way every other block is written.
    """

    box: dict[str, tuple[int, int, int, int]] = Field(min_length=1)
    primitives: tuple[Primitive, ...] = Field(min_length=1)


class PlateSpec(CuratedModel):
    """A page drawn from boxes of style primitives: the page a designer writes.

    The plate pours each part at its frame's own box through the composer's own functions
    (`flow/block_layout.render_primitives` + `flow/composition_effects.compile_effects`), so a
    page a designer wrote prints as the desk's page and no engine line names it. This is the
    half the atelier lacked: FD1's definition printed only from the lane tool
    `scripts/showcase_png.py`.
    """

    parts: tuple[PlatePart, ...] = Field(min_length=1)
    item_index: int = Field(default=0, ge=0)


class PagePart(PlatePart):
    """One reusable box a section prints on pages that own an item stating its slots.

    A section row states `page_parts`; each part is drawn after the section's page procedure
    on every page the section owns, bound to the page item at `item_index` among the items
    whose typed facts resolve every slot the part names (distinct slot answers, print order).
    A part whose slots no item on the page states prints nothing and states no finding.
    """

    item_index: int = Field(default=0, ge=0)
