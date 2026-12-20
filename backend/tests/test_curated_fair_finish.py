"""FairFinish: the two faults Fair's selection exposed on an already composed day.

A card whose only part is a picture already on the page must open nothing; it must not
crash `box_of` (flow/edition_sections.py, 17 November owner's rule). An offer from another desk
must be compared by its unclamped net score, so a variety penalty cannot hide behind a
zero weight (ADR-0088 a10 §6d).
"""

from __future__ import annotations

from dataclasses import replace

from app.curated.contracts.body_cut import HOUSE_RULE
from app.curated.editor import desk_plan, select
from app.curated.editor.signals import score
from app.curated.editor.types import Placement
from app.curated.flow.column_items import src_key
from app.curated.flow.section_types import Built
from app.curated.styles import load_style
from tests.curated_editor_fixtures import edit, edition, facts, house_bids


def test_a_card_of_an_already_drawn_picture_opens_nothing() -> None:
    """The second card for one picture prints no box, so no empty box reaches the page."""
    style = load_style()
    frame = next(one for one in style.frames if one.frame_id == "a4")
    item = facts("pictured", picture=True)
    assert item.picture is not None
    state = Built(
        style=style,
        plan=edit(edition(item)),
        facts={item.item_id: item},
        cuts={},
        frame_width=frame.content_px,
        column_width=frame.columns_px[0],
        gutter_px=frame.gutter_px,
        scale=0.0,
        drawn={src_key(item.picture.url)},
    )
    from app.curated.flow.feature_sections import _card_of

    assert _card_of(state, item, "column-picture") == []


def test_a_penalty_keeps_a_feature_s_net_below_zero() -> None:
    """A feature's stored weight stays non-negative; its net says how far it fell."""
    item = facts("f", minutes=8)
    cut = edition(item)
    points, _ = score(item, cut, remaining=60, bids=house_bids())
    placement = select.select(cut, penalties={"f": 50}, cut_rule=HOUSE_RULE, bids=house_bids())[0]
    assert placement.weight == 0
    assert placement.net_weight == points - 50


def test_an_offer_uses_net_weight_not_the_clamped_weight() -> None:
    """Two offers at weight 0 still differ: the less penalised one wins."""
    big = Placement(item=facts("a"), mode="preview", weight=0, net_weight=-1, reasons=())
    small = replace(big, item=facts("b"), net_weight=1)
    assert desk_plan._best_offer([("news", big), ("local", small)])[0] == "local"
