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
