"""Source-desk provenance for the review station.

One captured day states its reader's source desks, or it does not. This module is
the only place that decides which, so the station never turns an absent map into
a claim that the reader chose no desk, and the loop can name an older day.
"""

from __future__ import annotations

import json
from collections.abc import Callable, Mapping, Sequence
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
        str(source_id): str(desk)
        for source_id, desk in stated.items()
        if str(desk or "").strip()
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


def unstated_reason(edition_id: str) -> Reason:
    """The typed note that reaches the loop-state page check on an older day."""
    return Reason(kind="limit", code="source_desks.unstated", params={"edition": edition_id})


def compose_real_bundles(
    plans: Sequence[tuple[str, Any, Sequence[Any]]],
    style: Any,
    tables: Mapping[str, Any],
    answers: Mapping[str, Any],
    directories: Sequence[Path],
    bundle_of: Callable[..., dict[str, Any]],
) -> dict[str, dict[str, Any]]:
    """Compose every captured day once, carrying its stated desk map into the bundle.

    The six arguments are the edition plans, style, cut tables, answer key, day
    directories and the station's bundle composer (passed in to avoid a cycle).
    """
    bundles: dict[str, dict[str, Any]] = {}
    for name, plan, pool in plans:
        desks, stated = named_source_desks(name, directories)
        bundles[name] = bundle_of(
            kind="real",
            style=style,
            plan=plan,
            facts={item.item_id: item for item in pool},
            cuts=tables,
            answer=answers.get(name),
            source_desks=desks,
            desks_stated=stated,
        )
    return bundles
