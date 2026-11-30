"""The pictures an item prints, and the shape each one draws in.

Split out of `flow/pieces.py` (r11 merge, Direction5 took that file 12 lines past its
ceiling): a column's items are one responsibility, and *which* pictures an item has, in what
order, and how tall each draws is another. Nothing here chooses a size or a gap; the numbers
a full-width picture reads are the picture's own, as the facts measured them.

`src_key` is the address that decides "the same picture": two addresses of one file differ
only in the query (`?w=640`), and a paper that printed both printed one picture twice.
"""

from __future__ import annotations

from app.curated.contracts.facts import ItemFacts, Picture
from app.curated.contracts.picture_facts import of


def src_key(src: str | None) -> str:
    """The address that decides "the same picture": the host and the path, no query.

    Two addresses of one file differ only in the query (`?w=640`), and a paper that printed
    both printed one picture twice. A page's picture primitive carries only the address, so
    the key is worked out from the address alone.
    """
    url = src or ""
    _scheme, _, rest = url.partition("://")
    host, _, path = rest.partition("/")
    if not host:
        return url.partition("?")[0]
    # The query asks the server for a size; it is not part of the file's identity.
    return f"{host}/{path.partition('?')[0].partition('#')[0]}"


def pictures_of(item: ItemFacts) -> tuple[Picture, ...]:
    """An item's pictures in the order a reader meets them: its own, then its body's.

    The lead's opener may not repeat the picture the cover already shows (§8.0, the owner's
    decision of 16 November), so it takes the next one - a body image - and a item with one
    picture prints its opener without art. Two addresses of the same file (the query differs)
    are one picture, the way the facts' duplicate-picture rule counts them.
    """
    out: list[Picture] = []
    seen: set[str] = set()
    for picture in (
        *([item.picture] if item.picture is not None else []),
        *(block.picture for block in item.body if block.kind == "image" and block.picture),
    ):
        key = src_key(picture.url)
        if key in seen:
            continue
        seen.add(key)
        out.append(picture)
    return tuple(out)


def picture_aspect(item: ItemFacts) -> float:
    """A still's width over its height: what decides how tall a full-width picture draws.

    The facts state the shape twice: as measured pixels (`px_w`/`px_h`) and as the item's own
    `aspect` label. The label is used when the pixels are absent, and 0.0 means "unknown",
    which a full-width zone refuses: a picture drawn at the content width whose height no one
    measured is how a portrait still came out 860 px tall and took a page of its own.
    """
    picture = item.picture
    if picture is None:
        return 0.0
    shape = of(picture).capacity.shape
    if shape is not None and shape.aspect is not None:
        return shape.aspect
    capacity = of(picture).capacity
    if capacity.px_w and capacity.px_h:
        return capacity.px_w / capacity.px_h
    label = (capacity.aspect_label or "").replace(" ", "")
    if ":" in label:
        width, _, height = label.partition(":")
        try:
            return float(width) / float(height) if float(height) else 0.0
        except ValueError:
            return 0.0
    return 0.0
