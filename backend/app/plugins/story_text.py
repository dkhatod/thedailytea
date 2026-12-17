"""A fetched story's words made storable: its addresses absolute, its text free of controls.

Split out of `fullstory.py` when the story fetcher's parse moved off the event loop: what a page
carries that a database refuses (a relative picture address, a NUL or a control byte, a
zero-width mark the paper's type has no glyph for) is a rule about the payload, not about the
fetch. The fetcher and its tests import these names from `fullstory`, which re-exports them.
"""

from __future__ import annotations

from typing import Any
from unicodedata import category as _category
from urllib.parse import urljoin

from app.plugins.sdk import Item


def _tidy(item: Item, base: str) -> Item:
    """The story with every picture absolute and every text free of control bytes.

    Two things a page sends that a database refuses: a picture address relative to the
    page (`/img/a.png`, which the ingest's sizer cannot fetch and raises on), and a NUL
    or another control byte in the text (jsonb cannot store `\u0000`, so one stray byte
    failed a whole source live on the Hacker News feed).
    """
    payload = dict(item.get("payload") or {})
    body = payload.get("body")
    if isinstance(body, list):
        kept = []
        for block in body:
            if not isinstance(block, dict):
                kept.append(block)
                continue
            if block.get("kind") == "image":
                address = _absolute(base, block.get("url"))
                if address is None:
                    continue
                block = {**block, "url": address}
            kept.append(_clean_block(block))
        payload["body"] = kept
    summary = payload.get("summary")
    if isinstance(summary, str):
        payload["summary"] = _plain(summary)
    card = payload.get("image")
    if isinstance(card, dict):
        address = _absolute(base, card.get("url"))
        if address is None:
            payload.pop("image", None)
        else:
            payload["image"] = {**card, "url": address}
    return _with(item, payload)


#: The characters a page uses for layout rather than reading: C0 and C1 controls (a NUL
#: fails jsonb outright) and the "format" class (U+FEFF, U+200B, the soft hyphen). Live,
#: a byte-order mark from an extracted story had no glyph in the paper's type and the
#: composer refused the whole edition (`MetricsError: no advance for '\ufeff'`).
_LAYOUT = dict.fromkeys(
    [code for code in (*range(0x20), *range(0x7F, 0xA0)) if chr(code) not in "\t\n"], ""
)


def _plain(text: str) -> str:
    """The text without the characters no one reads."""
    return text.translate(_LAYOUT).translate(_INVISIBLE)


_INVISIBLE = dict.fromkeys(
    [code for code in range(0x110000) if _category(chr(code)) == "Cf" and code > 0x9F], ""
)


def _clean_block(block: dict[str, Any]) -> dict[str, Any]:
    """One block with every reading string made storable (compound included).

    Cleaned generically, so a future compound kind's nested cell words are
    made storable without surgery here; addresses and hrefs are left alone.
    """

    def cleaned(value: Any, key: str = "") -> Any:
        if isinstance(value, str):
            return value if key in ("url", "href") else _plain(value)
        if isinstance(value, list):
            return [cleaned(entry, key) for entry in value]
        if isinstance(value, dict):
            return {k: cleaned(v, k) for k, v in value.items()}
        return value

    return cleaned(dict(block))


def _absolute(base: str, address: object) -> str | None:
    """An address on the story's own site, or `None` when it names no fetchable file."""
    if not isinstance(address, str) or not address.strip():
        return None
    joined = urljoin(base, address.strip())
    return joined if joined.startswith(("http://", "https://")) else None


def _with(item: Item, payload: dict[str, Any]) -> Item:
    """The item with a different payload."""
    out = item.copy()
    out["payload"] = payload
    return out
