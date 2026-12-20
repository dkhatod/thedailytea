"""The four real nights the pairing falsifiers compose, or a named skip."""

from __future__ import annotations

import pytest

from app.curated.probes.review import OneDay, one_day_edition
from app.curated.flow import compose
from app.curated.styles import load_style
from tests.test_curated_editor_corpus import CORPUS

NIGHTLY = CORPUS.parent / "nightly"
DAYS = {
    "live-2026-11-16": CORPUS,
    "day-2026-11-29": NIGHTLY,
    "day-2026-11-30": NIGHTLY,
    "day-2026-12-01": NIGHTLY,
}


def real_nights() -> list[tuple[str, OneDay]]:
    """The four real nights, skipping a clone that does not hold them."""
    if not NIGHTLY.is_dir():
        pytest.skip("the nightly corpus is not in this clone")
    found = []
    for name, directory in DAYS.items():
        if not (directory / f"{name}.json").is_file():
            pytest.skip(f"{name} is not in this clone")
        found.append((name, one_day_edition(name, directory=directory, desks=True)))
    return found


def plan_of(day: OneDay, frame_id: str):
    """One real day composed on one frame with the house style."""
    style = load_style()
    facts = {item.item_id: item for item in day.pool}
    return compose(style=style, plan=day.plan, facts=facts, frame_id=frame_id)


def band_owner(group: str) -> str | None:
    """The page-end From More band's owner (a story id or `desk:<id>`), else None."""
    for prefix in ("preview:band-rows:", "preview:band:", "band:"):
        if group.startswith(prefix):
            return group.removeprefix(prefix)
    return None
