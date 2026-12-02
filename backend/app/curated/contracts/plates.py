"""Which picture a printed plate draws: the record its address names.

A plan's picture primitive states the item it belongs to (`picture_item_id`) and the address it
draws (`src`). An item's lead and its body pictures are different files, and a plate routinely
prints a body picture (an exhibit's detail frame, a page-end card, a form's panel). Resolving the
record by the item id alone hands back the lead: the judge then measures a picture that is not on
the page, and a pass that re-shapes a box uses the wrong aspect.

One helper, one answer, for every layer that holds a plan and the facts: the composer's
`form_compose`, the critic's `art.base`, and any later reader. It reads the item's own record and
matches by `src_key` — the same identity the composer dedupes files by — so a stored address with
a size query (`?w=640`) still finds its picture.
"""

from __future__ import annotations

from collections.abc import Sequence
from typing import TYPE_CHECKING

if TYPE_CHECKING:  # a name only: the runtime read is an object's own `url`
    from .blocks import Picture



def src_key(src: str | None) -> str:
    """The address that decides "the same picture": the host and the path, no query.

    Two addresses of one file differ only in the query (`?w=640`), and a paper that printed both
    printed one picture twice. A page's picture primitive carries only the address, so the key is
    worked out from the address alone. It lives here, with the resolver that uses it, because the
    composer and the judge both need it and the critic may not import the flow (import-linter).
    """
    url = src or ""
    _scheme, _, rest = url.partition("://")
    host, _, path = rest.partition("/")
    if not host:
        return url.partition("?")[0]
    return f"{host}/{path.partition('?')[0].partition('#')[0]}"


def printed_picture(
    src: str | None, lead: Picture | None, body: Sequence[Picture] = ()
) -> Picture | None:
    """The record a plate prints: the lead or a body picture its address names.

    `src` is the primitive's own address. A plate that states no address (an older plan) keeps
    the lead, which is what every caller read before this helper existed. `None` when neither the
    lead nor a body picture matches: an unmeasured plate, never a guessed one.
    """
    if not src:
        return lead
    key = src_key(src)
    if lead is not None and src_key(lead.url) == key:
        return lead
    for one in body:
        if src_key(one.url) == key:
            return one
    return lead


def body_pictures(item: object) -> tuple[Picture, ...]:
    """Every picture an item's body states, in reading order."""
    blocks = getattr(item, "body", ()) or ()
    return tuple(
        block.picture
        for block in blocks
        if getattr(block, "kind", None) == "image" and getattr(block, "picture", None) is not None
    )


__all__ = ["body_pictures", "printed_picture", "src_key"]
