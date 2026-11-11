"""The sequence runs where the witness is: on the slice path, and the plan says so.

`harness-local/answers.md` Q94 and Q98 §2. `plan_sequence` had no caller outside its tests, so
every real build passed `build_intent(sequence=None)` and the paginator's fallback decided: page
one is the front and everything after it reads. These tests hold the three things that make the
sequence *measured* rather than asserted:

1. `slice_report` plans one sequence **per shape** and hands each shape's own answer to its own
   contract. A sequence planned once and reused across shapes is the index-handoff defect.
2. The plan records what the sequence proposed, what each page carries, what it cost, and the
   refusal where the two differ — so a reviewer can diff the artifact against the drawn page.
3. A sequence that cannot be planned fails the build by name. The `sequence=None` fallback stays
   for the callers that have no sequence; it is not a place for a failure to hide.
"""

from __future__ import annotations

import json
from dataclasses import replace
from pathlib import Path

import pytest

from app.composition.intent import furniture, voice
from app.composition.intent.geometry import box
from app.composition.intent.pages import SequenceError
from app.composition.intent.report import slice_report

FIXTURES = Path(__file__).resolve().parents[2] / "scripts" / "slice" / "fixtures"
SURFACE = Path(__file__).resolve().parents[2] / "scripts" / "slice" / "surface"


def fixture() -> dict:
    return json.loads((FIXTURES / "synthetic.json").read_text())


def material(*items: dict) -> dict:
    return {"schema": 1, "name": "test", "blurb": "", "sections": [], "items": list(items)}


def paragraph(text: str) -> dict:
    return {"kind": "paragraph", "text": text}


def story(ident: str, *, blocks: int) -> dict:
    return {
        "id": ident,
        "title": f"Story {ident}",
        "source": "A Source",
        "byline": "A Source",
        "deck": "",
        "kind": "article",
        "url": f"https://example.invalid/{ident}",
        "body": [
            paragraph(f"Block {n} of {ident}, enough to be a paragraph.") for n in range(blocks)
        ],
    }


def build(tmp_path: Path, source: dict, *, shapes: tuple[str, ...] = ("a4", "phone")) -> dict:
    """Run the slice and return the plan files it wrote, keyed by shape."""
    slice_report(
        source,
        snapshot="test",
        origin="",
        out_dir=tmp_path,
        surface_dir=SURFACE,
        shapes=shapes,
        write=True,
    )
    return {
        shape: json.loads((tmp_path / "test" / f"plan-{shape}.json").read_text())
        for shape in shapes
    }


def test_the_slice_plans_a_sequence_per_shape_and_records_it(tmp_path, monkeypatch) -> None:
    """One call per shape, and each shape's plan carries the answer from its **own** call.

    The call is tagged, so a sequence planned once and reused across shapes cannot pass: the
    phone's plan would then name the A4 call.
    """
    # The picking pass owns the call now (`voice.plan_shapes`), so the instrument is there: a
    # monkeypatch on `pages` would record nothing and the assertion would pass by default, which is
    # the vacuous check this test exists to avoid.
    real = voice.plan_sequence
    calls: list[str] = []

    def tagged(profiles, stance, **kwargs):
        calls.append(stance.name)
        return replace(real(profiles, stance, **kwargs), stance=f"{stance.name}#{len(calls)}")

    monkeypatch.setattr(voice, "plan_sequence", tagged)
    plans = build(tmp_path, fixture())

    # One call asks the widest voice what the day earns (the choice); then one per shape.
    assert calls == ["broadside"] * 3, "the reference, then the sequence for each shape"
    assert plans["a4"]["geometry"]["reserve_from"] == "broadside#2"
    assert plans["phone"]["geometry"]["reserve_from"] == "broadside#3", (
        "the phone's plan must carry the phone's own call, not the A4 one"
    )


def test_the_plan_states_the_reserve_table_once_under_geometry(tmp_path) -> None:
    """`geometry.reserve` is the whole table for the shape; a page states what it was charged."""
    plans = build(tmp_path, fixture(), shapes=("a4",))
    plan = plans["a4"]
    charged = plan["geometry"]["reserve"]

    assert plan["geometry"]["reserve_from"] == "broadside"
    assert set(charged) >= {"front", "reading", "briefs", "close"}
    # Not the bare A4 box: a front's head is the stance's display step over two lines, so the table
    # is the shape **and** the words a page of that role prints (TASK-DK0352).
    assert charged["front"] > round(furniture.reserve(box("a4"), "front"), 1)
    assert charged["feature"] > charged["reading"], "a feature reserves more than a reading page"
    for page in plan["pages"]:
        assert page["reserve_px"] == charged[page["role"]], (
            f"page {page['number']} carries {page['role']} and was charged "
            f"{page['reserve_px']}, but the table says {charged[page['role']]}"
        )
        # The room is the page's, and a page of N columns holds N of them: `capacity_for` is
        # (content_h - reserve) x grid.columns, so the bound is the charge times the count this
        # page states. Read at one column it would refuse every two-column page (TASK-DK0326).
        room = round(box("a4").content_h - page["reserve_px"], 1) * page["grid"]["columns"]
        assert page["used_px"] <= room + 20, (
            "the charge is the number the page was cut against, not a decoration"
        )


def test_the_plan_records_the_proposed_role_the_page_carries_and_the_refusal(tmp_path) -> None:
    """A day of one three-block story: proposed, carried, priced — and what the front lacked.

    The plan is the artifact a reviewer diffs against what was drawn, so the states stay separate:
    `proposed` is the sequence's word for the material the page opens, `role` is what the page
    carries, and `earned`/`refused` says how it got there. Page one is the paper's **front**
    whatever the day has (`TASK-DK0347`), so a front is a *position*: it states no `earned` record
    (there is no role it had to win), and the day's shortfall is on the sequence's own page instead
    of being a refusal of a page the plan then prints.
    """
    plans = build(tmp_path, material(story("short", blocks=3)), shapes=("a4",))
    plan = plans["a4"]
    first = plan["pages"][0]

    assert [row["role"] for row in plan["sequence"]][:1] == ["front"], (
        "page one is the paper's front, or this test proves nothing"
    )
    assert plan["sequence"][0]["reason"]["params"]["short"] == ["blocks"], (
        "the front states the page-worth the day did not have"
    )
    assert first["proposed"] == "front"
    assert first["role"] == "front", "the page that opens the item carries its proposal"
    assert first["refused"] is None
    assert first["earned"] is None, "a front is a position: it wins no role to record"
    assert first["reserve_px"] == plan["geometry"]["reserve"]["front"]


def test_a_page_that_opens_nothing_new_records_no_proposal(tmp_path) -> None:
    """A continuation is not the sequence's page: it opens no item, so it proposes nothing."""
    plans = build(tmp_path, fixture(), shapes=("a4",))
    pages_out = plans["a4"]["pages"]

    assert len(pages_out) > 2, "the fixture must span pages, or the rule is untested"
    for page in pages_out[1:]:
        assert page["proposed"] is None, (
            f"page {page['number']} opens no item; a proposal for the item it continues is the "
            "index-handoff defect"
        )


def test_a_sequence_that_cannot_be_planned_fails_the_build_by_name(tmp_path) -> None:
    """Nothing to earn a front with: the build stops, and the error names the shape.

    The fallback (`sequence=None` → page one is the front) is for callers that have no
    sequence. A sequence that could not be planned is a failure, not a reason to fall back.
    """
    empty = material(
        {
            "id": "blank",
            "title": "Nothing to print",
            "source": "A Source",
            "byline": "",
            "deck": "",
            "kind": "article",
            "url": "https://example.invalid/blank",
            "body": [],
        }
    )
    with pytest.raises(SequenceError) as refused:
        build(tmp_path, empty, shapes=("phone",))

    assert refused.value.code == "no-page"
    assert refused.value.params["shape"] == "phone"
    # The material is one subject, so the choice picks the notebook voice and the failure names it
    # (`TASK-DK0294`): the message is about the voice the day was set in, not a global default.
    assert refused.value.params["stance"] == "field-notes", refused.value.params
    assert refused.value.params["refused"], "the failure names the roles it could not earn"
