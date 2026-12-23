"""Lossless brotli packing of canonical JSON documents at rest."""

from __future__ import annotations

import json
from typing import Any

import brotli

BROTLI_QUALITY = 11


def canonical_json(value: Any) -> bytes:
    """The deterministic UTF-8 JSON bytes one stored document encodes."""
    return json.dumps(value, sort_keys=True, separators=(",", ":"), ensure_ascii=False).encode(
        "utf-8"
    )


def pack_json(value: Any) -> bytes:
    """Canonical JSON text compressed with brotli quality 11."""
    return brotli.compress(canonical_json(value), quality=BROTLI_QUALITY)


def unpack_json(packed: bytes) -> Any:
    """The exact JSON value packed by `pack_json`."""
    return json.loads(brotli.decompress(bytes(packed)).decode("utf-8"))


def pack_bytes(body: bytes) -> bytes:
    """An arbitrary byte body compressed with brotli quality 11."""
    return brotli.compress(body, quality=BROTLI_QUALITY)


def unpack_bytes(packed: bytes) -> bytes:
    """The exact bytes compressed by `pack_bytes`."""
    return brotli.decompress(bytes(packed))


__all__ = [
    "BROTLI_QUALITY",
    "canonical_json",
    "pack_bytes",
    "pack_json",
    "unpack_bytes",
    "unpack_json",
]
