"""Load the historical mockup as current inputs for development compositions.

The source fixture stays at its historical version. A new composition must use
current contract versions; this adapter changes only the in-memory documents.
"""

import json
from pathlib import Path

from app.curated.contracts.common import SCHEMA_VERSION
from app.curated.contracts.editorial import EditorialPlan
from app.curated.contracts.facts import ItemFacts

MATERIAL = Path(__file__).resolve().parents[4] / "backend" / "tests" / "curated_fixture"


def fixture_facts() -> dict[str, ItemFacts]:
    """Every item in the converted mockup, keyed by its item id."""
    raw = json.loads((MATERIAL / "facts.json").read_text())["items"]
    return {
        key: ItemFacts.model_validate({**value, "schema_version": SCHEMA_VERSION})
        for key, value in raw.items()
    }


def fixture_editions() -> list[EditorialPlan]:
    """The mockup's editorial plans, prepared for a new composition."""
    raw = json.loads((MATERIAL / "editions.json").read_text())["editions"]
    return [
        EditorialPlan.model_validate({**edition, "schema_version": SCHEMA_VERSION})
        for edition in raw
    ]
