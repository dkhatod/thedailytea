"""A credit is not closing furniture: two facts, not one (TASK-DK0329).

`item-26` block 8, "In her natural habitat | Getty", sits in the source directly under the wire
photograph it credits, and `excluded.closing-furniture` removed it as "the platform's prompt, by
its own text" — so the paper printed a photograph and withheld its attribution. The rule now
needs the platform's own text **and** no picture above it. One predicate: `credits.credit_of`.
"""

from __future__ import annotations

from app.composition.intent.credits import credit_of
from app.composition.intent.records import Segment
from app.composition.intent.terms import Reason
from app.composition.intent.trailer import closing_exclusions


def _closing(start: int, end: int) -> Segment:
    return Segment(
        "closing",
        start,
        end,
        None,
        Reason("boundary", "boundary.closing-link-line", {"block": start}),
    )


def _body(*rows: dict) -> list[dict]:
    return [{"kind": kind, "text": text} for kind, text in rows]


def test_a_credit_under_its_picture_is_not_range_furniture():
    body = _body(
        ("paragraph", "The story ends here."),
        ("image", ""),
        ("paragraph", "In her natural habitat | Getty"),
        ("paragraph", "Read more"),
    )
    assert credit_of(body[2], body[1]) is not None
    excluded = closing_exclusions(body, (_closing(2, 4),), kind="closing")
    spans = [(row.start, row.end) for row in excluded]
    assert spans == [(3, 4)], f"the credit prints, the prompt does not: {spans}"


def test_a_prompt_with_no_picture_above_it_is_still_furniture():
    body = _body(("paragraph", "The story ends here."), ("paragraph", "Leave a comment"))
    excluded = closing_exclusions(body, (_closing(1, 2),), kind="closing")
    assert [(row.start, row.end) for row in excluded] == [(1, 2)]
    assert "the platform's prompt" in str(excluded[0].reason.params["why"])


def test_a_caption_shaped_line_with_no_picture_above_is_not_a_credit():
    caption = {"kind": "paragraph", "block": 3, "text": "In her natural habitat | Getty"}
    assert credit_of(caption, None) is None
    above = {"kind": "paragraph", "block": 2, "text": "prose"}
    assert credit_of(caption, above) is None
