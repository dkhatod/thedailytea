"""The plan states a device verdict once, at the edition, and a page states what is drawn from it.

`surface_plan()` used to write the edition's device verdicts onto every page as well, in a second
shape: the page copy carried each `reason` and no `used`. The drawer read the page copy, so a
device that printed was labelled "withheld" on every page (`harness-local/answers.md` Q82 §2).

The drawing half of that fix is `scripts/slice/tests/drawer.test.mjs`. This file holds the plan
end, because the drawer can only be right about what the plan states:

* the verdict lives at the edition level, in the shape the drawer reads — `used` beside `reason`;
* no page carries a second copy, and a page still states everything the surface draws from it —
  its reason, its folio, its regions.

Which device the fixture uses is not asserted here: the verdicts follow the contract, and that is
`test_composition_intent.py`'s subject. What matters to the drawer is the shape it reads.
"""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any

from app.composition.intent import build_intent, surface_plan

FIXTURE = Path(__file__).resolve().parents[2] / "scripts" / "slice" / "fixtures" / "synthetic.json"


def material() -> dict[str, Any]:
    return json.loads(FIXTURE.read_text())


def plan(shape: str = "a4") -> dict[str, Any]:
    return surface_plan(build_intent(material()), shape=shape)


def verdicts(built: dict[str, Any]) -> dict[str, Any]:
    """Every device verdict the drawer prints: its name, its class and its record."""
    return {**built["structure"], **built["devices"]}


def test_the_edition_states_every_verdict_in_the_shape_the_drawer_reads() -> None:
    stated = verdicts(plan())
    assert stated, "the fixture makes at least one device decision"
    for name, device in stated.items():
        assert isinstance(device["used"], bool), f"{name} states no `used` for the drawer to read"
        reason = device["reason"]
        assert reason["kind"] and reason["code"], f"{name} states no reason code"
        assert isinstance(reason["params"], dict), f"{name} reasons in prose rather than params"


def test_no_page_carries_a_second_copy_of_the_verdict() -> None:
    for shape in ("a4", "phone"):
        for page in plan(shape)["pages"]:
            assert "devices" not in page, f"{shape} page {page['number']} restates the devices"
            assert "structure" not in page, f"{shape} page {page['number']} restates structure"


def test_a_page_still_states_what_the_surface_draws_from_it() -> None:
    """The consolidation took the verdict and nothing else: the sheet is still drawn from here."""
    for shape in ("a4", "phone"):
        pages = plan(shape)["pages"]
        story = [page for page in pages if page["role"] != "close"]
        assert story, "the fixture has pages that print"
        for page in story:
            at = f"{shape} page {page['number']}"
            assert page["reason"]["code"], f"{at} says nothing about itself"
            assert page["folio"]["label"], f"{at} prints no folio"
            drawn = [
                block
                for region in page["regions"]
                for block in region.get("blocks", {}).get("body", ())
            ]
            assert drawn, f"{at} draws no source block"
        close = next(page for page in pages if page["role"] == "close")
        assert close["counts"]["edition_pages"] == len(story)
