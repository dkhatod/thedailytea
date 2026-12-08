"""Art bids: an item whose measured matte can be cut wins the place a figure can print.

The reader's paper printed 25 items and five pictures, and the four items with a measured
matte (728 to 1600 px) all landed in the "More" rundown, where a row prints a head and a rule.
The move, the clip and the gate were all built and none of them could reach a page: the editor
never offered the art a place.

So art is a bid measure, priced by a style row like every other capability. These tests are its
falsifiers: the same item, with and without a matte, must not be worth the same.
"""

from __future__ import annotations

from app.curated.contracts.picture_facts import PictureCutout, facts_for
from app.curated.editor.signals import score

from .curated_editor_fixtures import edition, facts, house_bids

WEIGHT = 30  # the style's `art` row: what a cuttable picture is worth today


def _with_matte(item, holds: int):
    picture = item.picture if item.picture is not None else None
    assert picture is not None, "the fixture states a picture"
    measured = facts_for(url=picture.url)
    cutout = PictureCutout(
        url="/cutouts/x.webp",
        kind="portrait",
        px_w=holds,
        px_h=holds // 2,
        model="birefnet",
        holds_px=holds,
    )
    facts = measured.model_copy(update={"cutout": cutout})
    return item.model_copy(update={"picture": picture.model_copy(update={"facts": facts})})


def test_an_item_with_a_matte_bids_more_than_the_same_item_without() -> None:
    plain_item = facts("i1", picture=True)
    art_item = _with_matte(plain_item, 728)
    day = edition(plain_item, art_item)
    plain, _ = score(plain_item, day, remaining=60, bids=house_bids())
    cut, reasons = score(art_item, day, remaining=60, bids=house_bids())
    assert cut - plain == WEIGHT, "the art row is what the matte is worth"
    art = [one for one in reasons if one.code == "art"]
    assert art and art[0].params["px"] == 728, "the reason states the matte it priced"


def test_a_picture_with_no_measured_matte_bids_nothing() -> None:
    """A photograph nobody measured is not art: it prints plainly and claims no figure."""
    plain_item = facts("i1", picture=True)
    _points, reasons = score(plain_item, edition(plain_item), remaining=60, bids=house_bids())
    assert not [one for one in reasons if one.code == "art"]
