"""The main-article opener rows: when a main opens on art, and the geometry it prints.

A row is style data — an ordered list of typed predicates over the measured facts — and the
style owns every number in it. Python reads the rows and the facts; it never branches on
`opener_id`. The type lives here rather than in `style.py` so a style contract that grows
its records (L1's split) and this row set can move without touching each other.
"""

from __future__ import annotations

from pydantic import Field

from .common import CuratedModel
from .form_route import FormPredicate


class MainOpener(CuratedModel):
    """One opener row: when it applies, and the geometry it prints.

    Python reads ordered rows and facts. It never branches on `opener_id`. A fifth row is
    style data; a bad row names this file, its key and the fix in the loader's error.
    """

    opener_id: str = Field(min_length=1)
    #: The engine's one predicate language (`form_route.FormPredicate`), over typed facts.
    #: An empty tuple is the default row: it applies when no earlier row does.
    predicates: tuple[FormPredicate, ...] = ()
    picture_columns: tuple[int, ...] = ()
    #: The column span a wide opener's picture prints across, at honest size (`(0, 1)` for
    #: both columns of an A4). Empty keeps the head block's own slot, which is a box, never
    #: a span: a wide picture that cannot span is not printed in the opener at all (§13).
    picture_span_columns: tuple[int, ...] = ()
    body_columns: tuple[int, ...] = (0, 1)
    #: The style's head block this row opens in, or "" for the block the item's shape asks
    #: for (`leadhead.lead_block`). A picture-led opener names a block that prints the
    #: picture first and the headline beneath it.
    head_block: str = ""
    #: The share of the page's box this row's head may occupy before the row is refused for
    #: room and the section's own head prints (0 disables the check).
    head_share: float = Field(default=0.0, ge=0, le=1)
    head_scale: str = "normal"
    deck_scale: str = "normal"
    measure: str = "columns"
    drop_cap: bool = True
    gutter_px: int = Field(default=16, ge=0)
    target_fill: float = Field(default=0.9, ge=0, le=1)
    max_pages: int = Field(default=2, ge=1, le=2)
