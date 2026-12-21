"""The picture census states what an edition owns, what the beat is offered, and the gap."""

from __future__ import annotations

from app.curated.probes.pool_census import census
from tests.curated_editor_fixtures import PRESETS, edit, edition, facts
from tests.test_curated_exhibit import STYLE


def _plan_of(pool):
    return edit(edition(*pool, preset=PRESETS["Morning tea"]), style=STYLE)


def test_a_video_thumbnail_is_material_the_beat_is_not_offered() -> None:
    """Three items whose only picture is their own: the census counts them as material, and
    the beat negotiation (body stills only) is offered none. This is GAP-53's gap as a number."""
    pool = [
        facts(f"v{index}", kind="video", picture=True, source=f"s{index}") for index in range(3)
    ]
    plan = _plan_of(pool)
    found = census(plan, {item.item_id: item for item in pool})
    assert found.items == 3
    assert (found.material, found.material_top, found.material_body) == (3, 3, 0)
    assert found.offered_to_beat == 0
    assert found.unoffered == 3


def test_an_item_with_no_picture_adds_nothing_to_the_material() -> None:
    pool = [facts("a1", picture=False)]
    found = census(_plan_of(pool), {"a1": pool[0]})
    assert found.material == 0
    assert found.usable_in_order == 0 and found.usable_offered == 0
