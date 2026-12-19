"""The folio's three slots read as three things (owner, 23 Nov).

`THE DAILY TEA8` is one word to the reader. The folio block owns the gap between its slots;
the reader draws the plan's x positions and invents no space. The same 8 px rule the shoot
measures on rendered ink is asserted here on the emitted plan, so the gate cannot pass a
page the composer already set tight.
"""

from __future__ import annotations

from itertools import pairwise

from app.curated.flow import compose
from app.curated.probes.fixture_inputs import fixture_editions, fixture_facts
from app.curated.styles import load_style

MIN_GAP_PX = 8


def test_the_folio_slots_have_room_between_them() -> None:
    style = load_style()
    plan = fixture_editions()[0]
    facts = fixture_facts()
    for frame_id in ("a4", "phone"):
        composed = compose(style=style, plan=plan, facts=facts, frame_id=frame_id)
        for page in composed.pages:
            slots = sorted(
                (one for one in page.primitives if one.role == "folio"),
                key=lambda one: one.x_px,
            )
            if len(slots) < 2:
                continue
            for first, second in pairwise(slots):
                ink = max((line.width_px for line in first.lines), default=0)
                gap = second.x_px - (first.x_px + ink)
                assert gap >= MIN_GAP_PX, (frame_id, page.n, gap)
