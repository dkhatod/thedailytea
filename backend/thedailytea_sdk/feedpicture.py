"""The picture a feed states outside an article's body (ADR-0127, ADR-0014 §pictures).

A feed may name a picture beside the entry instead of inside it: Yahoo Media RSS
`content`, its `thumbnail`, an image `enclosure`, or Apple's `itunes:image`. This
module reads that statement and says which element made it, so the colophon can
name the source of a picture rather than guess it (the reason code is
`picture.from_feed`).

An article's own body picture is the article and is chosen elsewhere
(`feedparse._image_card`); this module only answers when the body states none.
"""

from __future__ import annotations

import xml.etree.ElementTree as ET

#: Yahoo Media RSS: the publisher's own picture, stated beside the entry.
MEDIA = "{http://search.yahoo.com/mrss/}"
#: Apple's podcast namespace, whose `image` is a show's own cover.
ITUNES = "{http://www.itunes.com/dtds/podcast-1.0.dtd}"


def _address(node: ET.Element | None) -> str:
    """A picture element's address, by the attribute each element states it in."""
    if node is None:
        return ""
    for attribute in ("url", "href"):
        value = node.get(attribute)
        if value and value.strip():
            return value.strip()
    return ""


def _width_of(node: ET.Element) -> int:
    """The pixel width an element states, or 0 when it states none or states nonsense."""
    raw = node.get("width")
    if raw is None:
        return 0
    try:
        return max(0, int(raw))
    except ValueError:
        return 0


def feed_picture(node: ET.Element) -> tuple[str, str] | None:
    """The picture an entry states outside its body, and the element that stated it.

    The ordered list is the policy: Media RSS `content` (the publisher's own
    picture, the widest of several when it states sizes), then `thumbnail`, then
    an image `enclosure`, then Apple's `itunes:image`. Only image types count: a
    podcast's audio enclosure is a file, not a picture.
    """
    contents = [
        one
        for one in node.iter(f"{MEDIA}content")
        if (one.get("type") or "image/").startswith("image") and _address(one)
    ]
    if contents:
        widest = max(contents, key=_width_of)
        return _address(widest), "media:content"
    for element, tag in (
        ("media:thumbnail", f"{MEDIA}thumbnail"),
        ("enclosure", "enclosure"),
        ("itunes:image", f"{ITUNES}image"),
    ):
        for one in node.iter(tag):
            if element == "enclosure" and not (one.get("type") or "").startswith("image"):
                continue
            address = _address(one)
            if address:
                return address, element
    return None
