"""The mockup fixture, as contract documents.

`convert.mjs` turned `docs/mockups/curated-edition/material.js` and `days.js` into
three JSON files beside this module, and the pytest suite reads them:

- `facts.json` — every item the two mockups use, keyed by id;
- `editions.json` — the seven editions' editorial plans;
- `expectations.json` — the mockups' hand placements, for step 2 to reproduce.

The style ships as fragments, one per concern, because one document is over the
file ceiling. `app.curated.styles.load_style` merges them, and the merged document
is what validates; the loader is production code because the engine loads a style
with it too.
"""

from __future__ import annotations

import copy
import json
from collections.abc import Mapping
from functools import cache
from pathlib import Path
from typing import Any

from app.curated.contracts.common import SCHEMA_VERSION
from app.curated.contracts.editorial import EditorialPlan
from app.curated.contracts.facts import ItemFacts

FIXTURE = Path(__file__).parent


@cache
def _facts() -> dict[str, ItemFacts]:
    """Every fixture item, by id, as the cache keeps it."""
    raw = json.loads((FIXTURE / "facts.json").read_text())
    return {
        key: ItemFacts.model_validate({**value, "schema_version": SCHEMA_VERSION})
        for key, value in raw["items"].items()
    }


@cache
def _editions() -> list[EditorialPlan]:
    """The fixture editions, as the cache keeps them."""
    raw = json.loads((FIXTURE / "editions.json").read_text())
    return [
        EditorialPlan.model_validate({**value, "schema_version": SCHEMA_VERSION})
        for value in raw["editions"]
    ]


@cache
def _expectations() -> dict[str, Any]:
    """The mockups' hand placements: a test expectation, not a contract field."""
    return json.loads((FIXTURE / "expectations.json").read_text())


# The three caches above are process-wide, so the public readers hand out copies of what they
# hold: the models inside are frozen, but the dict and the list around them are not, and a test
# that added or dropped a key would add or drop it for every test after (the isolation failures
# of round 7: the suite passed alone and failed in a shuffled order).
def load_facts() -> dict[str, ItemFacts]:
    """Every fixture item, by id, in a copy the caller may edit."""
    return dict(_facts())


def load_editions() -> list[EditorialPlan]:
    """The fixture editions, in a copy the caller may edit."""
    return list(_editions())


def load_expectations() -> dict[str, Any]:
    """The mockups' hand placements, in a copy the caller may edit."""
    return copy.deepcopy(_expectations())


#: The fixture editions' short keys, and the fixture edition each one draws. The keys came
#: from the mockup's browser baseline (retired with the token sheet: `baseline-static.json` was
#: a measurement of `edition.html`'s own CSS); the mockup's item ids are short (`r1`) and the
#: contract's are prefixed (`d-reading-r1`), so a test asks for the key and composes the edition.
EDITIONS: dict[str, str] = {
    "morning": "material-morning",
    "weekend": "material-weekend",
    "reading": "days-reading",
    "watching": "days-watching",
    "quiet": "days-quiet",
    "heavy": "days-heavy",
    "nopix": "days-nopix",
}


def curated_placements(
    plans: Mapping[str, Mapping[str, object]],
) -> frozenset[tuple]:
    """Per frame/page: role, section, item ids in document order, feats.

    The one placements extraction shared by the differential oracle (planned
    vs stored page plans) and the curated-corpus snapshot (absolute compose
    semantics). Item ids keep first-appearance document order; feats are
    sorted, because their declaration order is not a placement decision.
    """
    out: set[tuple] = set()
    for frame_id, plan in plans.items():
        for page in plan.get("pages", []):  # type: ignore[union-attr]
            items: list[str] = []
            seen: set[str] = set()
            for primitive in page.get("primitives", []):  # type: ignore[union-attr]
                item_id = primitive.get("item_id")
                if item_id and str(item_id) not in seen:
                    seen.add(str(item_id))
                    items.append(str(item_id))
            out.add(
                (
                    str(frame_id),
                    int(page.get("n", 0)),  # type: ignore[union-attr]
                    str(page.get("role", "")),
                    str(page.get("section") or ""),
                    tuple(items),
                    tuple(sorted(str(feat) for feat in (page.get("feats") or []))),  # type: ignore[union-attr]
                )
            )
    return frozenset(out)
