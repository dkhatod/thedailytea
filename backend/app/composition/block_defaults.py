"""What a block prints as when the layout names nothing (ADR-0076; Q49, Q50).

A person writing a paper layout writes `{key, style, max}`: which slots, in what
order, and what each slot holds. The look, the width and the height were already
decided on their behalf, but the decision was spread over three modules —
`looks.resolve_look` picks the look from the block's role and its items' kinds,
`widths.resolve_width` reads an absent width as Automatic, and
`heights.height_rows` reads an absent height as "the measure decides". This
module states the resulting triple once, so a settings surface, a validator or a
test can ask "what will this block print as?" and get the composer's answer
instead of a second opinion.

**A default, never an override.** Nothing here is written back into a layout.
A saved layout that names a look, a width or a height keeps it, and the save
path stores only the keys the caller sent. A derived value is what the composer
will do when the key is absent — which is also why it must agree with the
composer, and `backend/tests/test_block_defaults.py` holds it to that.

**Only the look is a choice; width and height are the composer's.** A width
pinned from a style would not be a default at all: `arrange.honours_roles`
treats any pin as the reader overruling the arrangement, so a rail given a
narrow width by default would undo the lead-and-rail promise. Geometry is the
composer's discretion inside the slot (Q50), so the width and height a block
prints at when the layout is silent are Automatic.
"""

from __future__ import annotations

from collections.abc import Sequence
from dataclasses import dataclass

from app.composition.heights import AUTOMATIC_HEIGHT
from app.composition.looks import resolve_look
from app.composition.widths import AUTOMATIC, WIDEST


@dataclass(frozen=True, slots=True)
class BlockDefaults:
    """The look, width and height a block prints at when the layout is silent."""

    look: str
    width: str
    height: str


def block_defaults(
    *,
    style: str | None = None,
    item_types: Sequence[str] = (),
    media: str | None = None,
    fields: frozenset[str] | None = None,
) -> BlockDefaults:
    """The triple for a block written with its style alone.

    `style` is the block's role (`measure.BLOCK_STYLES`) and `item_types` the
    item kinds its selection admits, in the order the composer reads them — the
    first decides. `media` is a panel's media, which buys a tile whatever the
    kinds are. An empty `item_types` means "not known yet", which the catalogue
    answers with a brief.

    `fields` is what the block's items can carry (`looks.block_fields`), when
    the caller has seen them: a settings answer that promised a story for an
    item with no body would be the same defect one layer up. `None` is "not
    known", which is every settings read, and then no look is refused.

    The look is resolved at `widths.WIDEST`, the widest span a page has: that is
    the look the block takes when its span does not narrow it. Narrowing is the
    composer's, applied per span at compose time (`looks.resolve_look` walks
    `narrower`), and it is not a default — a block that prints at four columns
    narrows because the page gave it four columns, not because this module says
    a story is a brief.
    """
    # One home for the look rule: absent is exactly the path the composer takes
    # for a block whose layout names no look. Writing this value back prints the
    # same look wherever the look has room, which is why it is a default — and it
    # is not written back, because below that span silence is pinned by the role
    # while a written look narrows with the page.
    resolved = resolve_look(WIDEST, item_types, style=style, media=media, fields=fields)
    return BlockDefaults(look=resolved.look, width=AUTOMATIC, height=AUTOMATIC_HEIGHT)


__all__ = ["BlockDefaults", "block_defaults"]
