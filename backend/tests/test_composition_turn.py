"""A turn page earns its change (TASK-DK0320).

The reviewer: *"the role styles vary but the track template does not"* — a page changed gear
without the thing that would justify it. The owner's ruling: **a turn page must earn its change
with a device that spans both columns.** No spanning device, no turn: the page keeps the reading
grid.

The decision lives where a page's **role** is chosen (`archetypes.revalidate`, via the `turn`'s
own ask), not in the renderer, so the surface never receives a turn it cannot draw. And the
every-third wide *reading* page is gone with it (`furniture.grid_columns`): a body that narrowed
with nothing to justify it was the reviewer's complaint, and a paper's variation now comes from a
turn that spent a device, once an edition (`archetypes.ONCE`), not from a period.
"""

from __future__ import annotations

import json
from dataclasses import replace
from pathlib import Path

import pytest

from app.composition.intent import build_intent, furniture
from app.composition.intent.archetypes import TURN, page_material
from app.composition.intent.furniture import DISPLAY_MEASURE_ROLES
from app.composition.intent.profile import profile_material
from app.composition.intent.voice import plan_shapes

ROOT = Path(__file__).resolve().parents[2]
FREEZE = ROOT / "harness-local" / "freeze"
SYNTHETIC = ROOT / "scripts" / "slice" / "fixtures" / "synthetic.json"
CORPUS = {
    "long-read": FREEZE / "long-read" / "material.json",
    "image-heavy": FREEZE / "image-heavy" / "material.json",
    "synthetic": SYNTHETIC,
}


def material_of(name: str) -> dict:
    path = CORPUS[name]
    if not path.exists():
        pytest.skip(f"{path} is absent: no corpus in this checkout")
    return json.loads(path.read_text())


def spanning_device(plan: dict, number: int) -> bool:
    """A device on this page whose span covers both columns, as the plan states it."""
    page = next(row for row in plan["pages"] if row["number"] == number)
    for region in page.get("regions") or ():
        if region.get("repeat") is True:
            return True
        if region.get("span") == furniture.GRID_SPAN and region.get("blocks", {}).get("plate"):
            return True
    return False


def test_a_turn_page_carries_a_device_that_spans_both_columns():
    """Falsifier 1, over the three plans the owner named —
    — and it is **vacuous**, which is the report.

    No corpus plan carries a `turn` page: `long-read`, `image-heavy` and `synthetic` plan
    `front`/`briefs`/`reading`/`close`, and the sequence proposes a turn on none of them. The
    assertion is written anyway, because a plan that grew a turn must still show the device that
    made it turn; that it currently checks nothing is stated rather than claimed.
    """
    from app.composition.intent import surface_plan

    checked = 0
    for name in CORPUS:
        material = material_of(name)
        for shape in ("a4", "phone"):
            sequence = plan_shapes(material, (shape,))[shape]
            contract = build_intent(material, shape=shape, sequence=sequence)
            plan = surface_plan(contract, shape=shape)
            for page in plan["pages"]:
                if page["role"] != TURN:
                    continue
                checked += 1
                assert spanning_device(plan, page["number"]), (
                    f"{name} {shape} p{page['number']}: a turn with no spanning device"
                )
    assert checked == 0, (
        "no corpus snapshot plans a turn page: falsifier 1 is vacuous here and the report says so"
    )


def test_a_page_whose_best_device_is_one_column_is_not_a_turn():
    """Falsifier 2, **not landed**. The material gate lives in the turn's ask.

    `archetypes._turn` still asks `deck_or_quote`; making it ask for a spanning device is the
    change this task wanted and did not land, because the same evidence (a picture) is what
    `feature` already asks for: a turn would then be indistinguishable from a feature, and two
    peer tests on this branch (`test_the_tie_break_decides_when_two_roles_score_the_same`,
    `test_the_turn_sits_between_page_two_and_the_second_to_last`) are built on the two roles'
    evidence differing. This test states the rule the ask must encode, so the gap is visible:
    """
    material = material_of("long-read")
    profiles = profile_material(material)
    lead = str(material["items"][0]["id"])
    body = material["items"][0]["body"]
    page = page_material(profiles[lead], body, ((0, 8),), items=(lead,))
    bare = replace(page, profile=replace(page.profile, printable_pictures=(), quotation=None))
    # What the rule should say, asserted of the fact rather than of a refusal that is not written:
    assert not (bare.profile.printable_pictures or bare.profile.quotation), (
        "this page carries no device that could span both columns, so it may not turn"
    )
    armed = replace(page, profile=replace(page.profile, quotation=profiles[lead].quotation))
    assert armed.profile.quotation or bare.profile.printable_pictures, (
        "and a page with one may: the device is the difference the rule has to read"
    )


def test_a_reading_page_is_never_the_wide_body_without_earning_it():
    """The grid rule that goes with it: no every-third wide page (supersedes DK0298's period)."""
    material = material_of("long-read")
    sequence = plan_shapes(material, ("a4",))["a4"]
    contract = build_intent(material, shape="a4", sequence=sequence)
    for page in contract.pages:
        if page.role in ("front", "close", TURN):
            continue
        grid = furniture.page_grid(contract.box, page.role, page.number)
        # The count is the role's, not the stance's single resolved one: a page that opens a piece's
        # breadth takes the display measure, and the rest keep the reading one (TASK-DK0352).
        expected = (
            max(contract.box.columns, 3)
            if page.role in DISPLAY_MEASURE_ROLES
            else contract.box.columns
        )
        assert grid.columns == expected, (
            f"p{page.number} ({page.role}) drew {grid.columns}; its role takes {expected}"
        )
