"""The order test's corpus keys: duplicate edition names never collapse or overwrite."""

from __future__ import annotations

from pathlib import Path

import pytest

from tests.curated_fixture import load_editions, load_facts
from tests.curated_fixture.order_keys import day_rows


def test_duplicate_edition_names_keep_distinct_file_keys() -> None:
    """Two files sharing one edition name keep two rows and two distinct path keys."""
    plan = load_editions()[0]
    pool = list(load_facts().values())
    name = "room-wire-2026-12-02"
    days = [(name, plan, pool), (name, plan, pool)]
    paths = [
        Path("corpus/real/room-wire-2026-12-02.json"),
        Path("corpus/real/room-wire-mid-2026-12-02.json"),
    ]
    rows = day_rows(paths, days)
    assert len(rows) == len(days)
    assert [key for key, *_ in rows] == [str(one) for one in paths]
    assert len({key for key, *_ in rows}) == len(days)


def test_mismatched_paths_and_days_refuse_truncation() -> None:
    """Unequal path and day counts raise ValueError rather than dropping a file."""
    plan = load_editions()[0]
    pool = list(load_facts().values())
    day = ("room-wire-2026-12-02", plan, pool)
    paths = [
        Path("corpus/real/room-wire-2026-12-02.json"),
        Path("corpus/real/room-wire-mid-2026-12-02.json"),
    ]
    with pytest.raises(ValueError):
        day_rows(paths, [day])
    with pytest.raises(ValueError):
        day_rows(paths[:1], [day, day])
