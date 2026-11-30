"""Scenario days are reproducible from real items and stated study fields."""

from __future__ import annotations

import json
import sys
from pathlib import Path

import pytest

SCRIPTS = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(SCRIPTS))

from scenarios import _binge_items, _title_120  # noqa: E402

CORPUS = Path(__file__).resolve().parents[3] / "harness-local" / "corpus"
SCENARIOS = CORPUS / "scenarios"
GRABS = CORPUS / "grab"
pytestmark = pytest.mark.skipif(not SCENARIOS.is_dir(), reason="corpus is not local")


def test_title_scenario_uses_only_real_stated_strings() -> None:
    day = json.loads((SCENARIOS / "scenario-title-120.json").read_text())["items"][0]
    assert len(day["title"]) == 120
    source = json.loads((GRABS / "live-2026-11-28-events-watching-grab.json").read_text())
    real = next(item for item in source["items"] if item["item_id"] == day["item_id"])
    assert day["payload"]["summary"] == real["payload"]["summary"]


def test_binge_scenario_has_twelve_real_study_episodes() -> None:
    items = _binge_items(GRABS)
    assert [item["payload"]["episode"] for item in items] == list(range(1, 13))
    assert len({item["item_id"] for item in items}) == 12
    assert items[0]["payload"]["image"]["url"].startswith("https://s4.anilist.co/")


def test_title_helper_is_stable() -> None:
    item = {"title": "Real title", "payload": {"summary": "A real summary."}, "facts": {}}
    assert _title_120({**item, "title": "Real title " * 20}) == _title_120(
        {**item, "title": "Real title " * 20}
    )
