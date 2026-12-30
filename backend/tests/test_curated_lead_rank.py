"""Who leads the cover: the lead's key is the editor's weight, never a picture.

ADR-0123 decision 3 (owner, D208): **"A picture chooses the form, never the rank."** The
affordance a plate earns is a form fact — the alcove's treatment reads it — and this module
pins that it cannot move the lead, in either of the two places a plate used to reach the rank:
the key (`test_a_tall_plate_cannot_bury_the_heaviest_story`, where the fixture day's heaviest
item — `The Night Market`, weight 100, a 666x1000 portrait — scored 82.2 and lost to a weight-90
story) and the candidate pool (`test_a_plate_cannot_pick_the_lead_on_a_notice_only_day`).
A refused plate cannot promote a lighter notice either, for the same reason: no plate is read
here at all — a refusal is `picture_ok`, a fact the page draws by (`test_curated_hero_eligibility`).
"""

from __future__ import annotations

import pytest

from app.curated.contracts.picture_facts import PictureCapacity
from app.curated.contracts.score import art_capacity
from app.curated.editor.lead import eligible_leads
from app.curated.editor.types import Placement
from app.curated.flow.book import cuts_for
from app.curated.probes.review import compose, rhythm_score
from app.curated.styles import load_style
from tests.curated_editor_fixtures import edit, edition, facts, picture_of
from tests.curated_picture_fixtures import recast

STYLE = load_style()
CUTS = cuts_for(STYLE)


def _placement(
    item_id: str,
    *,
    weight: int = 7,
    mode: str = "full",
    picture: bool = True,
    px_w: int = 2400,
    px_h: int = 1600,
) -> Placement:
    item = facts(item_id, minutes=8, picture=picture)
    if picture:
        plate = recast(
            picture_of(item),
            capacity=PictureCapacity(px_w=px_w, px_h=px_h),
        )
        item = item.model_copy(update={"picture": plate})
    return Placement(item=item, mode=mode, weight=weight, reasons=(), net_weight=weight)  # type: ignore[arg-type]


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
    weights = [float(choice.reason.params["weight"]) for choice in choices]
    assert weights == sorted(weights, reverse=True), "candidates are in weight order"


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


def test_a_plate_cannot_pick_the_lead_on_a_notice_only_day() -> None:
    """The second door a plate used to reach the rank: the candidate pool.

    A day of unmarked notices has no reading feature, so the pool *was* cut to the plated
    candidates (`rule = "pictured_notice"`) and a lighter plated notice took the cover from a
    heavier plateless one. That is the same rank decision the key's multiplication made,
    wearing a different coat: a plate must neither lower a story nor admit one. The weights
    differ, so the item id cannot be doing the work here.
    """
    heavy = _placement("a-heavy", weight=10, mode="notice", picture=False)
    light = _placement("b-light", weight=9, mode="notice", px_w=666, px_h=1000)
    assert heavy.item.picture is None and light.item.picture is not None

    for pool in ([heavy, light], [light, heavy]):
        choices = eligible_leads(pool)
        assert choices[0].item_id == "a-heavy", "a plate admitted a lighter notice to the lead"
        assert choices[0].reason.params["rule"] == "heaviest_notice"
        assert [one.item_id for one in choices] == ["a-heavy", "b-light"]


def test_a_notice_only_day_leads_with_the_same_item_whether_its_heaviest_carries_a_plate() -> None:
    """The consuming plan and the cover: one lead, one paper, plate or no plate.

    Two notice-only days, identical but for a plate on the heavier notice, go through the whole
    editor and one a4 compose. The lead, the feature list and the weights are the same, so the
    *day* chose the lead; the plate only changes what the cover says about it. Composed, the
    plateless front states the form it took — `cover.picture_absent_on_lead`: "The editor's lead
    {item} has no picture of its own, so the front is set in type" — and page 1 prints the lead's
    own headline. This arm holds before the pool fix too (the reader's mark admitted the heavy
    notice either way), so the pool's falsifier is the unit test above, not this one.
    """
    day = {
        plated: edition(
            facts("heavy", kind="video", minutes=9, source="src3", creator="Cal", picture=plated),
            facts("light", kind="video", minutes=4, picture=True, source="src2", creator="Bea"),
            favourites=(["src3:cal"], []),
        )
        for plated in (False, True)
    }
    runs = {}
    for plated, one in day.items():
        plan = edit(one)
        page = compose(
            style=STYLE,
            plan=plan,
            facts={item.item_id: item for item in one.pool},
            cuts=CUTS,
            frame_id="a4",
            judge=rhythm_score,
        )
        runs[plated] = (plan, page)

    plateless_plan, plateless_page = runs[False]
    plated_plan, plated_page = runs[True]
    assert plateless_plan.lead == plated_plan.lead == "heavy"
    assert [one.item_id for one in plateless_plan.features] == [
        one.item_id for one in plated_plan.features
    ]
    assert [one.weight for one in plateless_plan.features] == [
        one.weight for one in plated_plan.features
    ]

    absent = [one for one in plateless_page.findings if one.code == "cover.picture_absent_on_lead"]
    assert len(absent) == 1 and absent[0].params["item"] == "heavy"
    assert not [one for one in plated_page.findings if one.code == "cover.picture_absent_on_lead"]

    printed = [
        line.text
        for part in plateless_page.pages[0].primitives
        if part.type == "text"
        for line in part.lines
    ]
    assert any("A title for heavy" in text for text in printed), (
        "the plateless lead is not on page 1"
    )
