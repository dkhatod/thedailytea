"""Load the historical mockup as current inputs for development compositions.

The source fixture stays at its historical version. A new composition must use
current contract versions; this adapter changes only the in-memory documents.
"""

import json
import re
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


def normalized_title(title: str) -> str:
    """A title's comparison key: lowercase words with punctuation and spacing folded."""
    return re.sub(r"[^a-z0-9]+", " ", title.lower()).strip()


def _preview_rank(item: ItemFacts) -> tuple[int, int, int, int, str]:
    """Keep one item per normalized title: richest material first, then item id."""
    paragraphs = sum(
        len(str(getattr(block, "text", "")))
        for block in (item.body or ())
        if getattr(block, "kind", "") == "paragraph"
    )
    return (
        0 if item.picture is not None else 1,
        0 if paragraphs else 1,
        -paragraphs,
        -(len(item.deck or "")),
        item.item_id,
    )


def _preview_decks() -> dict[str, str]:
    """The coherent standfirsts the preview fixture adds where the mockup states no deck."""
    raw = json.loads((MATERIAL / "preview_decks.json").read_text())
    return {str(key): str(value) for key, value in raw["decks"].items()}


def _preview_briefs() -> dict[str, str]:
    """The short preview briefs that keep a row's deck from echoing itself as its label."""
    raw = json.loads((MATERIAL / "preview_decks.json").read_text())
    return {str(key): str(value) for key, value in (raw.get("briefs") or {}).items()}


def preview_facts() -> dict[str, ItemFacts]:
    """The coherent preview pool: duplicate titles collapsed, preview decks supplied.

    `facts.json` holds five alternative mockup day pools side by side; a preview Edition
    built over every pool prints one title twice when two day variants name the same piece.
    Keep the richest variant of each normalized title (a picture beats none, a body or deck
    beats none, then the lower item id) so every unique title still prints once and no two
    distinct items carry one title into the preview. Items the mockup leaves without a
    printable deck take one from `preview_decks.json`, so More rows and page-end bands have
    the material they ask for.
    """
    kept: dict[str, ItemFacts] = {}
    for item in fixture_facts().values():
        key = normalized_title(item.title)
        current = kept.get(key)
        if current is None or _preview_rank(item) < _preview_rank(current):
            kept[key] = item
    decks = _preview_decks()
    briefs = _preview_briefs()
    out: dict[str, ItemFacts] = {}
    for item in sorted(kept.values(), key=lambda one: one.item_id):
        update: dict[str, object] = {}
        if item.item_id in decks:
            update["deck"] = decks[item.item_id]
        if item.item_id in briefs:
            update["brief"] = briefs[item.item_id]
        out[item.item_id] = item.model_copy(update=update) if update else item
    return out


def fixture_editions() -> list[EditorialPlan]:
    """The mockup's editorial plans, prepared for a new composition."""
    raw = json.loads((MATERIAL / "editions.json").read_text())["editions"]
    return [
        EditorialPlan.model_validate({**edition, "schema_version": SCHEMA_VERSION})
        for edition in raw
    ]
