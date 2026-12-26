"""Plain text of one plan primitive for the offline reading copy.

A drop cap's carved `initial_text` is not one of the primitive's printed lines, so the
reading copy joins it tight to the lines. The reading copy renders the projected plan,
which keeps `initial_text` and `lines`.
"""

from __future__ import annotations

from collections.abc import Mapping
from typing import Any


def primitive_text(primitive: Mapping[str, Any]) -> str:
    lines = primitive.get("lines")
    pieces: list[str] = []
    if isinstance(lines, list):
        for line in lines:
            if isinstance(line, Mapping) and isinstance(line.get("text"), str):
                pieces.append(line["text"])
    text = " ".join(piece for piece in pieces if piece).strip()
    initial = primitive.get("initial_text")
    if isinstance(initial, str) and initial:
        return initial + text
    if text:
        return text
    value = primitive.get("text")
    return value if isinstance(value, str) and value.strip() else ""
