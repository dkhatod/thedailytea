"""The feed's own `rel="next"` page address, shared by the feed plugins (SDK-only).

Split from `feedparse.py` when that module hit its recorded 738-line budget; a paged feed
(WordPress `?paged=2` / `?after=<date>`, Atom RFC 5005 archives) states the older page itself,
and following it is a separate responsibility from parsing one document into items.
"""

from __future__ import annotations

import xml.etree.ElementTree as ET
from urllib.parse import urljoin


def next_page_url(document: bytes, base_url: str) -> str | None:
    """The feed's own `rel="next"` page address (Atom, RSS `atom:link`, WordPress), or `None`.

    Paged feeds (WordPress `?paged=2` / `?after=<date>`, Atom RFC 5005 archives) state the
    older page themselves; the plugin follows it rather than guessing an offset. A relative
    href resolves against the page it came from.
    """
    if b"<!ENTITY" in document:
        return None
    try:
        root = ET.fromstring(document)  # noqa: S314 - entities refused above
    except ET.ParseError:
        return None
    for element in root.iter():
        if element.tag.split("}")[-1] != "link":
            continue
        if element.get("rel") != "next":
            continue
        href = element.get("href")
        if isinstance(href, str) and href.strip():
            return urljoin(base_url, href.strip())
    return None
