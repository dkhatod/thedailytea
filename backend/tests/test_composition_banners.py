"""An advertisement's picture is the same class as its text (TASK-DK0331).

`item-12` block 0 is a `1100x100` asset — eleven times wider than tall — sitting over the
item's head. The sponsor run's exclusion only reads prose, so no rule asked whether a *picture*
is an advertisement and the banner printed as the story's first row.

Two facts, neither enough alone: the shape is a banner, and the position is where an ad sits.
The second one is the reason a 16:9 plate at a head must still print, and it is why this file
has both directions.
"""

from __future__ import annotations

from app.composition.intent.segments import find_picture_exclusions


def _body(shape: tuple[int, int]):
    return [
        {"kind": "image", "url": "https://storage.ghost.io/c/a0/4c/plaid-mock-1100x100.png"},
        {"kind": "paragraph", "text": "This is a column about AI."},
    ]


def test_an_extreme_ratio_at_an_items_head_is_an_excluded_banner():
    dropped, kept = find_picture_exclusions(_body((1100, 100)), shapes={0: (1100, 100)})
    assert [(row.start, row.reason.code) for row in dropped] == [(0, "excluded.sponsor-banner")]
    assert dropped[0].reason.params == {"block": 0, "aspect": 11.0, "at": "item-head"}
    assert kept == (), "nothing is uncertain here: the shape and the position agree"


def test_a_sixteen_by_nine_plate_at_the_same_head_still_prints():
    dropped, _kept = find_picture_exclusions(_body((1600, 900)), shapes={0: (1600, 900)})
    assert dropped == (), "a 1.78 ratio is a photograph, not a banner"
