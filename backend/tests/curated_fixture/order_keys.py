"""Corpus day keys by file path, so repeated edition names cannot overwrite one another."""

from __future__ import annotations

from collections.abc import Sequence
from pathlib import Path

from app.curated.contracts.editorial import EditorialPlan
from app.curated.contracts.facts import ItemFacts

type Day = tuple[str, EditorialPlan, list[ItemFacts]]
type Row = tuple[str, str, EditorialPlan, list[ItemFacts]]


def day_rows(paths: Sequence[Path], days: Sequence[Day]) -> list[Row]:
    """One row per captured file, keyed by its path rather than its edition name."""
    return [
        (str(path), name, plan, pool) for path, (name, plan, pool) in zip(paths, days, strict=True)
    ]
