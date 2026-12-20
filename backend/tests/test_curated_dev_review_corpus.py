"""The station's private days: one node per captured day, both kinds in one index.

The station (`review.py`) composes the fixture editions beside the owner's captured days. The
fixtures are eight and cheap; the captured days are thirty bundles (fourteen legacy captures, their
`-desks` re-cuts, and the refetched re-cuts) and a cold compose cache charges ~26 s for a day.
Measured 13 December 2026: the two nodes that looped every day cost 611 s and 610 s, and the
first was killed by the 300 s guard, so it never reached its assertions. A day is therefore a
parameter, not a loop: a failure names its day, and every node is well under the guard.

The ids are read from the station's plan cache at collection, as `test_curated_every_item_once.py`
reads its days. That costs the station's plan layer once (140 s at a quiet machine, 275 s at load
11, measured 13 December 2026; `stages.py` records the same order for a cold pass) and keeps it out
of every node's budget: a day node is ~26 s of compose, never a 300 s guard candidate. The plan key
moves only on a facts/editor edit and is cached on disk, so a machine pays it once.

The slow node it makes safe: a cold plan layer landing inside the *first* day node made that node
301 s and the guard killed it (measured 13 December 2026, `live-2026-11-28-events`), which is the
monolith this module exists to remove.

The command node is the one node that cannot be sharded -- one directory and one index is the
claim -- so it is `slow` and states its measured cost.
"""

from __future__ import annotations

import json
from collections.abc import Callable
from copy import deepcopy
from functools import cache
from pathlib import Path
from typing import Any

import pytest

from app.curated.probes.review import (
    CORPUS,
    INDEX_NAME,
    build_fixture_bundles,
    build_real_bundles,
    index_of,
    main,
    real_day_plans,
)

#: The seven mockup editions, and the rundown edition the fixture states beside them (§8.0).
FIXTURES = 8


#: Every private edition the station composes: `PRIVATE` pairs the id the index lists a day under
#: with one bundle key it is composed from (a day has legacy and `-desks` re-cuts, and the index
#: collapses them by that id, so one node per id states the classification).
PRIVATE = sorted({plan.edition_id: name for name, plan, _pool in real_day_plans()}.items())

#: Every bundle the station composes for a private day, by the key it is composed under: each
#: re-cut is its own bundle, so each gets its own node.
PRIVATE_BUNDLES = sorted({name for name, _plan, _pool in real_day_plans()})


@cache
def _real_bundle_snapshot(name: str) -> dict[str, Any]:
    """One captured day's bundle, composed once: the day's nodes read this same snapshot."""
    return build_real_bundles(names=(name,))[name]


def _real_bundle(name: str) -> dict[str, Any]:
    """One captured day's bundle, a copy per reader (no two readers edit one bundle)."""
    return deepcopy(_real_bundle_snapshot(name))


@pytest.fixture(scope="module")
def fixture_bundles() -> Callable[[], dict[str, dict[str, Any]]]:
    """The fixed fixture editions, built once; every reader takes its own copy."""
    snapshot = build_fixture_bundles()

    def read() -> dict[str, dict[str, Any]]:
        return deepcopy(snapshot)

    return read


def test_no_captured_day_is_dropped_for_a_fixture(
    fixture_bundles: Callable[[], dict[str, dict[str, Any]]],
) -> None:
    """The merge that builds the index drops a real day only when a fixture took its key.

    The per-day nodes below prove each captured day lands private in the index; this proves the
    merge they depend on keeps them, from the ids alone -- no compose.
    """
    fixtures = set(fixture_bundles())
    if not CORPUS.is_dir():
        assert PRIVATE == []
        return
    assert PRIVATE, "the corpus is here, so its days belong in the index"
    taken = {edition_id for edition_id, _key in PRIVATE} & fixtures
    assert not taken, f"a fixture id takes a captured day out of the index: {sorted(taken)}"


@pytest.mark.parametrize(("edition_id", "key"), PRIVATE, ids=[row[0] for row in PRIVATE])
def test_a_private_day_is_marked_private_beside_the_fixtures(
    edition_id: str, key: str, fixture_bundles: Callable[[], dict[str, dict[str, Any]]]
) -> None:
    """One index, both kinds: the owner reads a real day beside the fixtures (per day)."""
    index = index_of({**fixture_bundles(), key: _real_bundle(key)})
    entries = {entry["edition_id"]: entry for entry in index["editions"]}
    entry = entries[edition_id]
    assert entry["kind"] == "real"
    assert entry["private"] is True
    assert [fixed["private"] for fixed in entries.values() if fixed["kind"] == "fixture"] == [
        False
    ] * FIXTURES


@pytest.mark.parametrize("name", PRIVATE_BUNDLES)
def test_a_real_day_is_a_bundle_of_its_own_kind(name: str) -> None:
    """Each captured day and every re-cut of it: the editor's plan, in both frames."""
    bundle = _real_bundle(name)
    assert bundle["kind"] == "real"
    assert bundle["inputs"]["reader_name"] == "Dhruv"
    assert bundle["inputs"]["preset"]["time"] in {"short", "medium", "long"}
    editorial = bundle["editorial"]
    if editorial["kind"] == "rundown":
        # A day with nothing to feature states that it is a rundown edition (§8.0): no
        # lead, no features, every item a rundown row.
        assert editorial["lead"] is None
        assert editorial["features"] == []
        assert editorial["counts"]["rundown"] >= 1
    else:
        assert editorial["lead"] in {f["item_id"] for f in editorial["features"]}
    refused = [frame for frame in bundle["frames"] if frame["refusal"] is not None]
    assert len(refused) in {0, 2}, "one frame refusing alone would be surprising"


@pytest.mark.slow
def test_the_command_writes_both_kinds_where_it_says(tmp_path: Path) -> None:
    """`--out` is one directory, and the index there names every edition it wrote.

    Slow: the command composes every edition it can, 172 s on a cold compose cache (measured
    13 December 2026: 30 private bundles and 8 fixtures). It cannot be sharded -- one directory
    and one index is the claim -- so the slow lane pays it. The per-day nodes above carry the
    classification and the merge; this one carries the end-to-end command.
    """
    main(["--out", str(tmp_path)])
    index = json.loads((tmp_path / INDEX_NAME).read_text())
    assert len(index["editions"]) == len(list(tmp_path.glob("*.json"))) - 1
    kinds = {entry["edition_id"]: entry["kind"] for entry in index["editions"]}
    expected = {"fixture", "real"} if CORPUS.is_dir() else {"fixture"}
    assert set(kinds.values()) == expected
    for edition_id, entry in kinds.items():
        document = json.loads((tmp_path / f"{edition_id}.json").read_text())
        assert document["kind"] == entry
