"""The dev fixture the reader's development route draws (plan step 1, interface item 6).

`uv run python -m app.curated.probes.skeleton` writes one page plan to
`frontend/src/lib/curated/fixtures/lead.json`, and the reader's dev route reads that
file. It exists because step 1 has no facts builder yet: the material is the converted
mockup in `backend/tests/curated_fixture/`, and step 3 replaces that with real facts.

The fixture is committed, so a test regenerates it and compares: the engine's output is
the fixture, or the test says the committed one is stale.
"""

from __future__ import annotations

import json
import sys
from pathlib import Path
from typing import Any

from app.curated.contracts.editorial import EditorialPlan
from app.curated.contracts.facts import ItemFacts
from app.curated.contracts.picture_facts import facts_for
from app.curated.flow import compose_lead, cuts_for
from app.curated.probes.fixture_inputs import fixture_editions, fixture_facts
from app.curated.styles import load_style
from app.curated.typeset import load_cut

#: The edition whose lead is the long article of page kit §7.2: headings and quotes.
EDITION = "days-reading"

ROOT = Path(__file__).resolve().parents[4]

#: The committed page plan the dev route draws.
FIXTURE = ROOT / "frontend" / "src" / "lib" / "curated" / "fixtures" / "lead.json"

#: The lead whose picture the fixture draws, and where that picture lives.
#:
#: The conversion keeps a picture's shape and label and drops its url (it was read from a static
#: mockup), so the reader's picture path (ADR-0090 §4) would never draw an image from this fixture
#: and the first sheet's eager picture could not be tested. A real item's picture states a url, so
#: the dev command states one for this one picture. Nothing else in the material changes.
PICTURE_ITEM = "d-reading-r1"
PICTURE_URL = "https://images.example.com/the-long-shore/tide-mill.jpg"


def build_fixture(metrics_dir: Path | None = None) -> dict[str, Any]:
    """Compose the fixture edition's lead and return it as the JSON the reader reads."""
    style = load_style()
    plan, facts = _material(EDITION)
    cuts = cuts_for(style) if metrics_dir is None else _tables(style, metrics_dir)
    page_plan = compose_lead(style=style, plan=plan, facts=facts, cuts=cuts)
    return json.loads(page_plan.model_dump_json())


def write_fixture(path: Path = FIXTURE, metrics_dir: Path | None = None) -> Path:
    """Write the fixture, indented so a person can read it in a diff."""
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(build_fixture(metrics_dir), indent=2, ensure_ascii=False) + "\n")
    return path


def _tables(style: Any, metrics_dir: Path) -> dict[str, Any]:
    """The style's cuts, read from another directory: how a test proves a missing table fails."""
    return {
        font.metrics_id: load_cut(font.metrics_id, metrics_dir) for font in style.fonts.values()
    }


def _material(edition_id: str) -> tuple[EditorialPlan, dict[str, ItemFacts]]:
    """One edition's editorial plan and every item's facts, from the converted mockup.

    Step 3's editor and facts builder replace this: the flow must not read a file, and
    a development command is the one place a fixture path belongs.
    """
    facts = fixture_facts()
    item = facts[PICTURE_ITEM]
    if item.picture is None:
        raise ValueError("the mockup lead must have a picture")
    picture = item.picture
    prior = picture.facts.affordance.refusal
    stated = facts_for(
        url=PICTURE_URL,
        capacity=picture.facts.capacity,
        palette=picture.facts.palette,
        colour=picture.facts.colour,
        missing=prior == "missing_file",
        refusal=prior if prior in ("author_image", "source_chrome") else None,
        renditions=picture.facts.renditions,
        absent=picture.facts.absent,
        content_hash=picture.facts.content_hash,
        enlargement=picture.facts.enlargement,
    )
    facts[PICTURE_ITEM] = item.model_copy(
        update={"picture": picture.model_copy(update={"url": PICTURE_URL, "facts": stated})}
    )
    plan = next(edition for edition in fixture_editions() if edition.edition_id == edition_id)
    return plan, facts


if __name__ == "__main__":
    written = write_fixture()
    sys.stdout.write(f"wrote {written.relative_to(ROOT)}\n")
