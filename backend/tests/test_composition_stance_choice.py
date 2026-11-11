"""The material chooses a stance, and the plan says why (`TASK-DK0294`).

Two stances on disk carry a whole design as data and, until this task, no plan named one: the
engine had a vocabulary of voices it never selected. The choice is the material's, the reason is
structured, and the plan states both — so an archived edition can be re-argued by its evidence.

The four falsifiers, in order: every plan carries `stance` with a registered reason; two materials
reach two stances; a voice that refuses a role the day earns is not chosen and the rejection is
recorded; and the same material set in two voices gives two plans that differ only in the voice.
"""
from __future__ import annotations

import json
from pathlib import Path

import pytest

from app.composition.intent import build_intent, surface_plan, voice
from app.composition.intent.profile import profile_material
from app.composition.intent.vocabulary import spellings

ROOT = Path(__file__).resolve().parents[2]
FROZEN = ROOT / "harness-local" / "freeze"


def _material(snapshot: str = "long-read") -> dict:
    """The frozen corpus when it is here, else a skip that says why the case cannot run."""
    path = FROZEN / snapshot / "material.json"
    if not path.exists():
        pytest.skip(
            f"harness-local/freeze/{snapshot}/material.json is absent: the private corpus is "
            f"git-ignored, so this measurement has no input here"
        )
    return json.loads(path.read_text())


def _one_item(corpus: dict, item_id: str = "item-00") -> dict:
    """One item alone: a single-subject day, which is what a notebook voice is for."""
    item = next(row for row in corpus["items"] if row["id"] == item_id)
    return {**corpus, "items": [item]}


def test_every_plan_carries_a_stance_and_a_registered_reason():
    """Falsifier 1: `{name, label, reason}`, and the reason's code is one the register holds."""
    corpus = _material()
    for shapes in (("a4",),):
        schedule = voice.plan_shapes(corpus, shapes)
        plan = surface_plan(build_intent(corpus, shape=shapes[0], sequence=schedule[shapes[0]]))
    stance = plan["stance"]
    assert set(stance) == {"name", "label", "reason", "gestures"}, stance
    # The gesture budget and what it spent: a spanning device is drawn from it, so a plan with no
    # spanning device can say why (TASK-DK0298 Phase B, falsifier 3).
    # **Both numbers moved with the allowance, and the mechanism is two steps (TASK-DK0347,
    # `5791e4dd`).** The budget is `stance.air.gestures(pages_for(...))`, and `pages_for` asked for
    # four sheets — `len(printable)`, one per item — and asks for fifteen now (a sheet per eight of
    # the day's blocks, the index and the close reserved out of the ceiling). `gestures` cuts at
    # `SHORT_EDITION_PAGES = 6`, so the day is a long edition and `broadside`'s `long` budget of 3
    # replaces its `short` budget of 2. With the third gesture affordable the search plans a `turn`
    # sheet (`['front', 'reading', 'turn', 'reading', 'close']`), so it spends one: `0` -> `1`.
    assert stance["gestures"] == {"spent": 1, "budget": 3}, stance["gestures"]
    assert stance["name"] == schedule["a4"].stance
    assert stance["label"] in {"Broadside", "Field Notes"}, stance["label"]
    reason = stance["reason"]
    assert reason["kind"] == "stance" and reason["code"] in voice.VOICE_CODES, reason
    assert reason["code"] in set(spellings()), "an emitted code must be registered"
    assert reason["params"]["items"] >= 1, "the evidence is a reading of the material"
    # The contract artifact carries the same choice, and the plan did not invent it.
    assert schedule["a4"].stance_reason is not None
    assert schedule["a4"].stance_reason.as_dict() == reason


def test_two_materials_reach_two_stances():
    """Falsifier 2: one stance reachable is not a choice. Both directions, with the evidence."""
    corpus = _material()
    many = voice.choose_stance(profile_material(corpus))
    one = voice.choose_stance(profile_material(_one_item(corpus)))
    assert many.stance.name == "broadside", many.reason.as_dict()
    assert one.stance.name == "field-notes", one.reason.as_dict()
    assert many.reason.code == "stance.many-sources"
    assert one.reason.code == "stance.one-subject"
    assert many.reason.params["items"] == len(corpus["items"])
    assert one.reason.params["items"] == 1
    assert many.reason.params["roles"] != one.reason.params["roles"], "the roles are evidence too"


def test_the_wanted_voice_is_chosen_when_it_can_carry_the_day():
    """Falsifier 3, the other side: a day the wanted voice **can** print gets that voice.

    This test's old premise was that a single short item earns `briefs`, which `field-notes` does
    not print, so a one-item day fell back to `broadside` with the rejection recorded. Page one
    became the paper's front (`TASK-DK0347`), a one-item day earns `{front, close}`, and the voice
    `choose_stance` *wants* for one item is eligible — so the choice is the wanted one, with no
    rejection, which is the rule working rather than being worked around. The refused side is
    `test_a_stance_that_does_not_carry_the_day_is_refused_by_name`.
    """
    corpus = _material("sparse")
    choice = voice.choose_stance(profile_material(corpus))
    assert choice.reason.code == "stance.one-subject", choice.reason.as_dict()
    assert set(choice.reason.params["roles"]) == {"front", "close"}, (
        "a one-item day opens a front and closes; it no longer earns a briefs page"
    )
    assert choice.stance.name == "field-notes", "the wanted voice, and an eligible one"
    assert "rejected" not in choice.reason.params, "nothing was ineligible"
    # The premise is still the stance file's: `field-notes` does not print a briefs page.
    text = (ROOT / "backend/app/composition/stance/data/field-notes.toml").read_text()
    section = text.split("[pages]")[1].split("[devices]")[0]
    allowed = section.split("allowed")[1].split("]")[0]
    assert "briefs" not in allowed, "the test's premise: field-notes does not allow briefs"


def test_the_same_material_in_two_voices_differs_by_the_voice_and_its_grid():
    """Two voices, two plans: the stance names itself, and its count reaches the paginator.

    Before Phase B the pages were identical either side of the voice, because a stance could not
    reach the paginator. It reaches it now (TASK-DK0298): broadside sets two columns, field-notes
    one, and what fits on a page - including which device it can carry - follows the grid. What
    the voice does not choose is which story leads: that is the sequence's, and it stays.
    """
    corpus = _material()
    alone = _one_item(corpus)
    plans, contracts = {}, {}
    for name in ("broadside", "field-notes"):
        schedule = voice.plan_shapes(alone, ("a4",), stance=name)
        contracts[name] = build_intent(alone, shape="a4", sequence=schedule["a4"])
        plans[name] = surface_plan(contracts[name])
    assert plans["broadside"]["stance"]["name"] == "broadside"
    assert plans["field-notes"]["stance"]["name"] == "field-notes"
    assert json.dumps(plans["broadside"]) != json.dumps(plans["field-notes"])
    assert plans["broadside"]["pages"][0]["item"] == plans["field-notes"]["pages"][0]["item"], (
        "the voice does not choose which story leads"
    )
    # The stance's count reaches the pages it draws: broadside's reading pages take two columns and
    # field-notes' one. The **display** measure (three for broadside) belongs to a display role, and
    # it is asked of the role rather than of a sheet: a one-piece paper has no index sheet to show
    # it on (`TASK-DK0347`), and leaning on that sheet for the number was the test reading a
    # furniture page as evidence about the body.
    from app.composition.intent import furniture

    for name, reading in (("broadside", 2), ("field-notes", 1)):
        widest = max(row["grid"]["columns"] for row in plans[name]["pages"] if row.get("grid"))
        assert widest == reading, f"{name}: the stance's count reaches the page's grid"
    assert furniture.page_grid(contracts["broadside"].box, "index").columns == 3, (
        "a display role draws the stance's widest count that clears its band"
    )
    assert furniture.page_grid(contracts["field-notes"].box, "index").columns == 1, (
        "field-notes offers one count, so one is its display measure"
    )
    # An override carries no choice reason: nobody's evidence picked it, and the plan says null.
    assert plans["field-notes"]["stance"]["reason"] is None
