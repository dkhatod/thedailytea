"""A numbered subhead is a subhead, not the start of a new piece (TASK-DK0321).

The plan marked "4 — Sacred margins" as a `section_opener` and the surface drew it as
one: 30px, sans, uppercase, tracked, in the accent. Two facts were wrong — it is not a
new piece of material, and it is not a paragraph. `subheads.is_subhead` is the one home
for the first; the block kind the row states is the second.
"""

from __future__ import annotations

from app.composition.intent.contract import build_intent
from app.composition.intent.segments import Segment
from app.composition.intent.subheads import SUBHEAD_KIND, is_subhead
from tests.test_composition_gate_integrity import material, mixed_body


def _owners() -> dict[str, Segment]:
    contract = build_intent(material(mixed_body()))
    return {segment.kind: segment for segment in contract.segments_of("item-1").segments}


def test_a_section_of_the_story_is_a_heading_and_opens_nothing():
    owner = _owners()["section"]
    row = {"kind": "paragraph", "block": owner.start, "text": "1 — The second section"}
    assert is_subhead(row, owner) is True
    assert row["kind"] == SUBHEAD_KIND == "heading"


def test_the_story_itself_keeps_its_kind_and_its_opener():
    owner = _owners()["lede"]
    row = {"kind": "paragraph", "block": owner.start, "text": "A story"}
    assert is_subhead(row, owner) is False
    assert row["kind"] == "paragraph"


def test_a_row_that_does_not_start_the_section_is_left_alone():
    owner = _owners()["section"]
    row = {"kind": "paragraph", "block": owner.start + 1, "text": "the paragraph under it"}
    assert is_subhead(row, owner) is False
    assert row["kind"] == "paragraph"


def test_the_opener_lands_after_a_pictures_credit():
    """Page 11 of `long-read`: picture, its credit, then the run. The opener named the run
    on the credit, so the reader met the photograph's words under a run label and the
    credit drifted from its plate (TASK-DK0321)."""
    from app.composition.intent.subheads import carries_opener, opener_block

    rows = [
        {"kind": "image", "block": 7, "url": "https://example.test/photo.jpg"},
        {"kind": "paragraph", "block": 8, "text": "In her natural habitat | Getty"},
        {"kind": "paragraph", "block": 9, "text": "None of this is to excuse where it landed."},
    ]
    class Run:
        start, end, kind = 8, 12, "closing"
    assert opener_block(rows, Run) == 9, "the credit keeps its picture; the opener waits"
    assert [carries_opener(rows, at, Run) for at in range(3)] == [False, False, True]


def test_a_run_that_opens_with_its_own_credit_keeps_the_credit_first():
    from app.composition.intent.subheads import opener_block

    rows = [
        {"kind": "paragraph", "block": 2, "text": "A paragraph of the story above."},
        {"kind": "paragraph", "block": 9, "text": "Photo: The Daily Tea"},
    ]
    class Run:
        start, end, kind = 9, 12, "closing"
    assert opener_block(rows, Run) == 9, "a credit under no picture is the run's own first row"


_PLANS = [
    f"harness-local/slice/out/{snapshot}/plan-{shape}.json"
    for snapshot in ("long-read", "image-heavy", "sparse", "synthetic")
    for shape in ("a4", "phone")
]


def _credit_shaped(text: str) -> bool:
    """A caption's shape: a licence or a pipe, in one line."""
    return " | " in text or "Getty" in text


def test_no_opener_lands_on_a_pictures_credit_in_any_plan():
    """The falsifier, on every plan on disk: an opener that prints before its run must not
    separate a picture from the credit that names it (TASK-DK0321). Skips when the local
    plans are absent — they are untracked artifacts."""
    import json
    from pathlib import Path

    root = Path(__file__).resolve().parents[2]
    found = [path for path in (root / name for name in _PLANS) if path.exists()]
    if not found:
        return
    checked = 0
    for path in found:
        plan = json.loads(path.read_text())
        for page in plan.get("pages") or []:
            for region in page.get("regions") or []:
                rows = (region.get("blocks") or {}).get("body") or []
                for at, row in enumerate(rows):
                    opener = row.get("section_opener") or {}
                    if opener.get("prints") != "before":
                        continue
                    above, credit = rows[at - 1] if at else {}, row
                    assert not (
                        str(above.get("kind")) == "image"
                        and str(credit.get("kind")) in ("paragraph", "heading")
                        and len(str(credit.get("text") or "")) <= 80
                        and _credit_shaped(str(credit.get("text") or ""))
                    ), f"{path.name} p{page['number']}: opener splits a credit"
                    checked += 1
    assert checked > 0, f"no `prints: before` opener in {len(found)} plans: nothing checked"
