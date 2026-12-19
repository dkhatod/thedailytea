"""Source-desk provenance for the review station.

One captured day states its reader's source desks, or it does not. This module is
the only place that decides which, so the station never turns an absent map into
a claim that the reader chose no desk, and the loop can name an older day.
"""

from __future__ import annotations

import json
from collections.abc import Mapping, Sequence
from pathlib import Path
from typing import Any

from app.curated.contracts.common import Reason


def day_source_desks(document: Mapping[str, Any]) -> tuple[dict[str, str], bool]:
    """The source desks a day states, and whether it stated them at all.

    An older capture has no `source_desks` key: the station uses an empty map and
    records the absence instead of pretending the reader named no desk.
    """
    stated = document.get("source_desks")
    if not isinstance(stated, dict):
        return {}, False
    mapping = {
        str(source_id): str(desk) for source_id, desk in stated.items() if str(desk or "").strip()
    }
    return mapping, True


def named_source_desks(name: str, directories: Sequence[Path]) -> tuple[dict[str, str], bool]:
    """The stated desks of one captured day, found by the plan's edition id."""
    stem = name.removesuffix("-desks").removesuffix("-refetched-desks")
    for directory in directories:
        path = directory / f"{stem}.json"
        if path.is_file():
            return day_source_desks(json.loads(path.read_text()))
    return {}, False


def station_source_desks(name: str) -> tuple[dict[str, str], bool]:
    """The stated desks of one captured day, from the day's own file."""
    from app.curated.dev.review import CORPUS, REFETCHED

    return named_source_desks(name, (REFETCHED, CORPUS))


def unstated_reason(edition_id: str) -> Reason:
    """The typed note that reaches the loop-state page check on an older day."""
    return Reason(kind="limit", code="source_desks.unstated", params={"edition": edition_id})
