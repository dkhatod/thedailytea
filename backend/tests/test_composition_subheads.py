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


def test_a_stated_caption_is_bound_to_its_picture_and_asserted():
    """The source said it: the credit keeps its picture and the plan claims nothing it did not
    get. The shape heuristic is not consulted at all (TASK-DK0321)."""
    from app.composition.intent.subheads import carries_opener, credit_of, opener_block

    rows = [
        {"kind": "image", "block": 7, "url": "https://example.test/photo.jpg"},
        {"kind": "paragraph", "block": 8, "text": "In her natural habitat", "caption": True},
        {"kind": "paragraph", "block": 9, "text": "None of this is to excuse where it landed."},
    ]

    class Run:
        start, end = 8, 12

    assert credit_of(rows[1], rows[0]) == {
        "stated": True,
        "params": {"block": 8, "under": 7, "chars": 22},
    }
    assert opener_block(rows, Run) == 9
    assert "unverified" not in rows[1], "the source stated it: there is nothing to be unsure of"
    assert [carries_opener(rows, at, Run) for at in range(3)] == [False, False, True]


def test_a_shape_only_credit_is_recorded_as_unverified_and_still_moves_the_opener():
    """The source said nothing: the plan states the inference instead of asserting it, and the
    behaviour the opener fix landed does not regress (TASK-DK0321)."""
    from app.composition.intent.subheads import opener_block

    rows = [
        {"kind": "image", "block": 7, "url": "https://example.test/photo.jpg"},
        {"kind": "paragraph", "block": 8, "text": "In her natural habitat | Getty"},
        {"kind": "paragraph", "block": 9, "text": "None of this is to excuse where it landed."},
    ]

    class Run:
        start, end = 8, 12

    assert opener_block(rows, Run) == 9, "the credit keeps its picture: the opener waits"
    assert rows[1]["unverified"] == {
        "kind": "unverified",
        "code": "credit.shape-only",
        "params": {"block": 8, "under": 7, "chars": 30},
    }


def test_a_run_that_opens_with_a_stated_credit_is_not_unverified():
    """A credit under no picture is the run's own first row. When the source states it, the
    opener stays with it and nothing is marked (TASK-DK0321)."""
    from app.composition.intent.subheads import opener_block

    rows = [
        {"kind": "paragraph", "block": 2, "text": "A paragraph of the story above."},
        {"kind": "paragraph", "block": 9, "text": "Photo: The Daily Tea", "credit": "Tea"},
        {"kind": "paragraph", "block": 10, "text": "The run continues here."},
    ]

    class Run:
        start, end = 9, 12

    assert opener_block(rows, Run) == 9
    assert "unverified" not in rows[1]


def test_the_sweep_reports_how_many_credits_are_unverified_today():
    """The number is the point: how many credits does the paper print on a shape alone? Prints
    it, and refuses a record that states no reason (TASK-DK0321)."""
    import json
    from pathlib import Path

    root = Path(__file__).resolve().parents[2]
    found = [path for path in (root / name for name in _PLANS) if path.exists()]
    if not found:
        return
    counted: list[str] = []
    for path in found:
        plan = json.loads(path.read_text())
        for page in plan.get("pages") or []:
            for region in page.get("regions") or []:
                for row in (region.get("blocks") or {}).get("body") or []:
                    record = row.get("unverified") or {}
                    if record.get("code") != "credit.shape-only":
                        continue
                    assert record["params"]["block"] == row["block"], "the record names its row"
                    assert isinstance(record["params"]["under"], int), "and its picture"
                    counted.append(f"{path.parent.name}/{path.stem} p{page['number']}")
    print(f"\ncredits unverified (shape only): {len(counted)}")
    for name in counted:
        print(f"  {name}")
    if not counted:
        # The assertion above is untouched; the guard against a vacuous pass becomes a skip with
        # its reason. No plan on this corpus draws a credit row at all (checked: zero rows match
        # a caption's shape), so the rule has no producer here — a green tick would claim
        # otherwise (ADR-0085's negative consequence says the same).
        import pytest

        pytest.skip("no plan draws a credit row: the record has no producer on this corpus")


def test_a_page_that_states_its_head_prints_no_opener_naming_it():
    """`long-read` A4 page 1 drew "On having zero motion" as the head, under the deck, and
    again as an opener: the same words twice on the page a reader starts from. The plan knows
    the page's head, so the plan refuses the second printing — `openerView` cannot, it is given
    a row and an opener, never the head (TASK-DK0321)."""
    from app.composition.intent.subheads import carries_opener

    class Run:
        start, end, title, kind = 6, 9, "On having zero motion", "lede"

    rows = [
        {"kind": "paragraph", "block": 6, "text": "Our interviews with Adam Sandler."},
        {"kind": "paragraph", "block": 7, "text": "A second paragraph of the same piece."},
    ]
    assert carries_opener(rows, 0, Run, "On having zero motion") is False, (
        "the head already prints those words: no opener may print them again"
    )
    assert carries_opener(rows, 0, Run, "Blackbird Spyplane") is True, (
        "a head that names something else does not suppress the opener"
    )
    assert carries_opener(rows, 0, Run, None) is True, "no stated head, nothing to duplicate"


def _opener_title(row: dict) -> str:
    return str((row.get("section_opener") or {}).get("title") or "").strip()


def test_no_page_prints_its_own_head_twice_in_any_plan():
    """The falsifier over all eight plans: no opener names the words its page already states as
    the head — and an opener naming *different* material still draws (TASK-DK0321)."""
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
                head = str((region.get("blocks") or {}).get("title") or "").strip()
                rows = (region.get("blocks") or {}).get("body") or []
                named = [
                    row.get("block")
                    for row in rows
                    if head and _opener_title(row) == head
                ]
                assert named == [], f"{path.name} p{page['number']}: the head prints twice"
                checked += sum(1 for row in rows if row.get("section_opener"))
    assert checked > 0, f"no opener at all in {len(found)} plans: the falsifier checked nothing"


def test_a_credit_whose_picture_is_on_another_page_is_recorded_with_both_pages():
    """A page break between a picture and the line that names it. The plan states the broken
    association and the two pages, and moves nothing (TASK-DK0321)."""

    class Span:
        def __init__(self, start, end):
            self.start, self.end = start, end

    class Page:
        def __init__(self, number, start, end):
            self.number, self.ranges = number, (Span(start, end),)

    body = [
        {"kind": "paragraph", "block": 0, "text": "A paragraph of the run."},
        {"kind": "image", "block": 1, "url": "https://example.test/photo.jpg"},
        {"kind": "paragraph", "block": 2, "text": "Regrettable circumstances | Getty"},
    ]
    pages = [Page(3, 0, 2), Page(4, 2, 3)]
    from app.composition.intent.subheads import separated_credit

    credit = {"kind": "paragraph", "block": 2, "text": "Regrettable circumstances | Getty"}
    record = separated_credit(credit, body, pages, 4)
    assert record == {"block": 2, "picture": 1, "page": 4, "picture_page": 3}
    assert separated_credit(body[2], body, pages, 3) is None, "its picture is on its own page"


def test_a_credit_with_its_picture_on_its_own_page_is_not_separated():
    class Span:
        def __init__(self, start, end):
            self.start, self.end = start, end

    class Page:
        def __init__(self, number, start, end):
            self.number, self.ranges = number, (Span(start, end),)

    from app.composition.intent.subheads import separated_credit

    body = [
        {"kind": "image", "block": 1, "url": "https://example.test/photo.jpg"},
        {"kind": "paragraph", "block": 2, "text": "In her natural habitat | Getty"},
    ]
    assert separated_credit(body[1], body, [Page(11, 1, 3)], 11) is None


def test_a_section_numeral_alone_is_a_subhead():
    """`long-read` A4 page 9 printed `I.` as body copy at 15px, and the paragraph under it read
    as floating because nothing anchored it. Two facts: the block *is* the numeral
    (`segments.MARK_NUMERAL`), and it is alone — the whole block, no sentence around it."""
    owner = _owners()["lede"]
    row = {"kind": "paragraph", "block": 3, "text": "I."}
    assert is_subhead(row, owner) is True
    assert row["kind"] == "heading"


def test_a_numeral_inside_a_sentence_stays_a_paragraph():
    owner = _owners()["lede"]
    row = {"kind": "paragraph", "block": 3, "text": "I. was not there."}
    assert is_subhead(row, owner) is False
    assert row["kind"] == "paragraph"
