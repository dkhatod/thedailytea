"""Who leads the cover: the lead's key is the editor's weight, never a picture.

ADR-0123 decision 3 (owner, D208): **"A picture chooses the form, never the rank."** The
affordance a plate earns is a form fact — the alcove's treatment reads it — and this module
pins that it cannot move the lead. `test_a_tall_plate_cannot_bury_the_heaviest_story` is the
falsifier: before the fix the fixture day's heaviest item (`The Night Market`, weight 100, a
666x1000 portrait) scored 82.2 and lost the lead to a weight-90 story.
"""

from __future__ import annotations

import pytest

from app.curated.contracts.score import art_capacity
from app.curated.editor.lead import eligible_leads
from app.curated.editor.types import Placement
from tests.curated_editor_fixtures import facts, picture_of


def _placement(
    item_id: str,
    *,
    weight: int = 7,
    picture: bool = True,
    px_w: int = 2400,
    px_h: int = 1600,
) -> Placement:
    item = facts(item_id, minutes=8, picture=picture)
    if picture:
        plate = picture_of(item).model_copy(update={"px_w": px_w, "px_h": px_h})
        item = item.model_copy(update={"picture": plate})
    return Placement(item=item, mode="full", weight=weight, reasons=(), net_weight=weight)


def test_art_capacity_is_one_fact_and_never_the_lead_key() -> None:
    """ADR-0123 decision 3: "A picture chooses the form, never the rank."

    The affordance stays one recorded fact — the art director reads it for the alcove's
    treatment — but it is not a term in the lead's key. At equal weight the item id alone
    breaks the tie, so the smaller plate can lead. The ids are chosen to oppose the plates:
    the old `weight * art_capacity` key led with `z-big-plate`, which is the defect.
    """
    assert art_capacity(None) == 1.0
    small = _placement("a-small-plate", px_w=640, px_h=637)
    big = _placement("z-big-plate", px_w=3000, px_h=2250)
    assert art_capacity(small.item.picture) == pytest.approx(0.75)
    assert art_capacity(big.item.picture) == 1.0

    choices = eligible_leads([big, small])
    assert choices[0].item_id == "a-small-plate", "the plate ranked the lead"
    reason = choices[0].reason
    assert reason.code == "editor.lead_eligible"
    assert reason.params["art_capacity"] == pytest.approx(0.75), "the form fact is still recorded"
    assert float(reason.params["score"]) == pytest.approx(
        float(reason.params["worth"]) * float(reason.params["art_capacity"])
    )
    keys = [(-choice.reason.params["weight"], choice.item_id) for choice in choices]
    assert keys == sorted(keys), "candidates are in weight order, not affordance order"


def test_a_tall_plate_cannot_bury_the_heaviest_story() -> None:
    """The measured defect, on the fixture day's own numbers.

    `The Night Market` (weight 100, a 666x1000 portrait) scored 82.2 against `The ferry
    adds a 6:10 sailing` (weight 90, a 1777x1000 plate), so a tall honest picture chose a
    lighter lead. A plate may not put a heavier story below a lighter one. The weights
    differ, so this is not the item-id tie-break wearing a disguise.
    """
    heavy = _placement("a-heavy", weight=100, px_w=666, px_h=1000)
    light = _placement("b-light", weight=90, picture=False)
    assert art_capacity(heavy.item.picture) == pytest.approx(0.8222222222222222)
    assert light.item.picture is None

    choices = eligible_leads([light, heavy])
    assert choices[0].item_id == "a-heavy", "a picture chose the rank"
    assert choices[0].reason.params["weight"] == 100


def test_a_plate_grants_no_promotion_to_a_lighter_story() -> None:
    """The same rule from the other side, and honestly not a falsifier.

    `art_capacity` never exceeds 1, so the old key could only demote a plated story, never
    promote one: this arm passed before the fix too. It is kept as the contrast that names
    the real shape of the defect — the demotion, not a promotion.
    """
    heavy = _placement("a-heavy", weight=100, picture=False)
    light = _placement("b-light", weight=90, px_w=3000, px_h=2250)

    choices = eligible_leads([light, heavy])
    assert choices[0].item_id == "a-heavy"
