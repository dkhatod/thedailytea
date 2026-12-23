"""Decode stored item-version payload columns for database test assertions."""

from __future__ import annotations

from collections.abc import Iterable
from typing import Any

from app.repositories.item_payload import payload_object


def decoded_rows(rows: Iterable[Any]) -> list[dict[str, Any]]:
    return [
        {**dict(row), "payload": payload_object(row["payload"], row["payload_brotli"])}
        for row in rows
    ]
