"""Lossless brotli packing of one item version payload when it shrinks the row."""

from __future__ import annotations

import json
from collections.abc import Mapping
from typing import Any

from app.core.storage_codec import pack_bytes, unpack_bytes


def payload_object(payload: Any, packed: Any) -> dict[str, Any]:
    """The payload stored either inline as JSONB or packed in brotli bytea."""
    if packed is not None:
        value = json.loads(unpack_bytes(bytes(packed)).decode("utf-8"))
        return value if isinstance(value, dict) else {}
    return payload if isinstance(payload, dict) else {}


def payload_storage(payload: Mapping[str, Any]) -> tuple[str, bytes | None]:
    """The JSONB text and optional brotli bytes to bind for one version payload."""
    text = json.dumps(
        payload, default=str, sort_keys=True, separators=(",", ":"), ensure_ascii=False
    )
    packed = pack_bytes(text.encode("utf-8"))
    if len(packed) < len(text.encode("utf-8")):
        return "{}", packed
    return text, None


def open_at(payload: Mapping[str, Any]) -> str | None:
    value = payload.get("open_at")
    if value is None:
        return None
    return value if isinstance(value, str) else str(value)


__all__ = ["open_at", "payload_object", "payload_storage"]
