"""The pixel size an inline data URI states in its own PNG or GIF header."""

from __future__ import annotations

import base64
import binascii


def data_uri_px(uri: str) -> tuple[int, int] | None:
    """The size an inline PNG or GIF states in its own header, or `None`."""
    header, _, payload = uri.partition(",")
    if not payload or "base64" not in header:
        return None
    try:
        raw = base64.b64decode(payload[:64] + "=" * (-len(payload[:64]) % 4), validate=False)
    except (ValueError, binascii.Error):
        return None
    if raw.startswith(b"\x89PNG\r\n\x1a\n") and len(raw) >= 24:
        return int.from_bytes(raw[16:20], "big"), int.from_bytes(raw[20:24], "big")
    if raw[:6] in (b"GIF87a", b"GIF89a") and len(raw) >= 10:
        return int.from_bytes(raw[6:8], "little"), int.from_bytes(raw[8:10], "little")
    return None


__all__ = ["data_uri_px"]
