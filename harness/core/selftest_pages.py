"""Split selftest rows into budget pages: standard rows and rows that need their own 90 s pool."""

from __future__ import annotations

from typing import TYPE_CHECKING

if TYPE_CHECKING:
    from harness.core.selftest import Manifest, Row


def pages(manifest: Manifest, only: str | None = None) -> list[list[Row]]:
    if only is not None:
        return [[row for row in manifest.rows if row.name == only]]
    standard = [row for row in manifest.rows if not row.own_budget]
    own = [row for row in manifest.rows if row.own_budget]
    return [page for page in (standard, own) if page]
