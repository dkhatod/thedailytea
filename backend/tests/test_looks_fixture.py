"""The looks fixture is the solver's own output, not a hand-written page.

The Playwright calibration measures what each look draws against what the
composer reserved, so the fixture must carry real placements, real frozen
looks and real frozen facets. If this test fails, regenerate:

    PYTHONPATH=backend uv run python -m tests.looks_fixture \\
        > frontend/src/lib/server/fixtures/looks-edition-no1.json
"""

from __future__ import annotations

import json
from pathlib import Path
from typing import cast

from tests.looks_fixture import build


def _fixture() -> dict[str, object]:
    return cast(dict[str, object], build())


def _items() -> list[dict[str, object]]:
    return cast(list[dict[str, object]], _fixture()["items"])


def test_the_looks_fixture_is_the_current_solver_output() -> None:
    path = (
        Path(__file__).resolve().parents[2]
        / "frontend/src/lib/server/fixtures/looks-edition-no1.json"
    )
    assert json.loads(path.read_text()) == build()


def test_the_fixture_carries_every_look_the_calibration_measures() -> None:
    looks = {cast(dict[str, object], item["display"]).get("look") for item in _items()}
    assert looks == {"tile", "row", "line", "agenda"}


def test_every_fixture_placement_freezes_its_look_and_facets() -> None:
    fixture = _fixture()
    assert fixture["composerVersion"] == "8"
    for item in _items():
        display = cast(dict[str, object], item["display"])
        assert display.get("look"), item["sectionKey"]
        facets = display.get("facets")
        frozen = cast(dict[str, object], facets)
        assert frozen.get("title"), item["sectionKey"]


def test_an_agenda_entry_carries_the_day_header_it_charged() -> None:
    agenda = [i for i in _items() if cast(dict[str, object], i["display"]).get("look") == "agenda"]
    labelled = [i for i in agenda if cast(dict[str, object], i["display"]).get("day")]
    assert labelled, "the agenda spans more than one day, so a header is charged"
    assert all(i["type"] == "event" for i in agenda)


def test_a_tile_freezes_the_block_aspect_not_each_picture() -> None:
    tiles = [i for i in _items() if cast(dict[str, object], i["display"]).get("look") == "tile"]
    assert tiles
    aspects = {
        tuple(cast(list[int], cast(dict[str, object], i["display"])["aspect"])) for i in tiles
    }
    assert len(aspects) == 1, "one block, one aspect"
    wide, tall = aspects.pop()
    assert abs(wide / tall - 16 / 9) < 1e-6
