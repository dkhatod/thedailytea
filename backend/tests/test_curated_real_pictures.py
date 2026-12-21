"""Every picture a real day draws has the shape something states (page kit §5a).

These tests read a real day's *bundle* - the cover, the opener, the body, the notices, both
frames - and ask of every picture primitive whose picture it is and whether its box is the shape
the style states. The corpus is private and optional: without it the tests skip, and the flow's
own tests still pin the rule (test_curated_sections.py's `unsized` cases).
"""

from __future__ import annotations

import pytest

from app.curated.contracts.style import PictureStretch, Style
from app.curated.probes.review import CORPUS, build_real_bundles, real_day_plans
from app.curated.styles import load_style
from tests.picture_corpus_facts import (
    PAPER_ART,
    addresses,
    bundle_pictures,
    bundle_pools,
    by_address,
    find_picture,
    owned,
    shape_ratio,
    strip_lead_shape,
)

#: The day the manager reviewed, which has pictures with and without facts' shapes.
DAY = "heavy-2026-11-14"

#: The day whose cover and opener drew the same still (the owner's review, 16 November).
DAY_WATCHING = "watching-2026-11-15"

pytestmark = pytest.mark.skipif(not CORPUS.is_dir(), reason="the private corpus is not here")


@pytest.fixture(scope="module")
def bundles() -> dict[str, dict]:
    """The real bundles, composed and copied once for the whole module."""
    return build_real_bundles()


@pytest.fixture(scope="module")
def real_days() -> list:
    """The captured legacy days and their facts, read once for the whole module."""
    from app.curated.probes.review import _real_days

    return list(_real_days())


def _with_unsized_row(shape: str) -> Style:
    """The style with the row an unsized picture of an unstated kind takes (§5a)."""
    style = load_style()
    return style.model_copy(
        update={
            "picture_stretch": [
                one for one in style.picture_stretch if one.picture_kind != "unspecified"
            ]
            + [PictureStretch(picture_kind="unspecified", shrink=0.6, grow=1.6, aspect=shape)]
        }
    )


def _src_on(bundle: dict, page_n: int, frame_id: str = "a4") -> list[str]:
    """Every picture's address on one page of one frame of a bundle."""
    frame = next(f for f in bundle["frames"] if f["frame"]["frame_id"] == frame_id)
    page = next(one for one in frame["plan"]["pages"] if one["n"] == page_n)
    return [one["src"] for one in page["primitives"] if one["type"] == "picture" and one["src"]]


def test_a_real_days_lead_picture_appears_once_on_the_spread(bundles: dict) -> None:
    """§8.0, the owner's decision of 16 November: the lead's picture appears once on a spread.

    The cover (page 1) shows the lead's picture; the opener (page 2) must not repeat it. It
    prints the item's second picture, or no picture at all. Watching-2026-11-15 drew the same
    still on both pages before this rule.
    """
    bundle = bundles.get(DAY_WATCHING)
    assert bundle is not None, f"the corpus does not hold {DAY_WATCHING}"
    lead = bundle["editorial"]["lead"]
    assert lead is not None
    kind = bundle["items"][lead]["kind"]
    cover = _src_on(bundle, 1)
    opener = _src_on(bundle, 2)
    assert cover, "the cover shows the lead's picture"
    if kind == "video":
        # A watch head prints the video's own still on the opener (page kit §5): the still is
        # the block, so the spread repeats it by design.
        assert opener, "a video's opener prints its still"
        return
    twice = set(cover) & set(opener)
    assert not twice, f"the same picture on both pages: {twice}"


def test_every_picture_names_the_item_whose_picture_it_is(bundles: dict) -> None:
    """§2.10: every picture names an owner whose own addresses prove its `src`.

    Generated paper art cannot name an owner and prints as ground furniture.
    """
    pools = bundle_pools(bundles, real_day_plans())
    checked = 0
    paper: list[dict] = []
    for name, bundle in bundles.items():
        buckets = addresses(pools[name])
        for frame in bundle["frames"]:
            if frame["plan"] is None:
                continue
            for page in frame["plan"]["pages"]:
                for one in page["primitives"]:
                    if one["type"] != "picture":
                        continue
                    src = one["src"]
                    where = f"{name}/{frame['frame']['frame_id']} p{page['n']}"
                    assert src, f"{where}: picture has no address"
                    if src.startswith(PAPER_ART):
                        paper.append(one)
                        continue
                    owner = one.get("picture_item_id")
                    assert owner, f"{where}: no owner"
                    assert owner in buckets, f"{name}: the owner {owner} has no facts"
                    assert owned(buckets[owner], src), (
                        f"{where}: {src[-40:]} is not {owner[:8]}'s picture"
                    )
                    checked += 1
    assert checked, "the corpus prints owned pictures"
    assert paper, "the corpus prints generated paper art"
    assert all(
        one.get("role") == "ground" and not one.get("item_id") and not one.get("picture_item_id")
        for one in paper
    ), "paper art is generated ground furniture, never an item's picture"


def test_a_real_day_draws_its_pictures_at_the_shape_the_style_states(
    bundles: dict, real_days: list
) -> None:
    """Every picture box matches its own shape fact, or the style's for an unsized picture."""
    style = load_style()
    bundle = bundles.get(DAY)
    assert bundle is not None, f"the corpus does not hold {DAY}"
    pool = next(one[2] for one in real_days if one[0] == DAY)
    by_url = by_address(pool)
    pictures = bundle_pictures(bundle)
    assert pictures, "the day draws pictures"
    wrong: list[tuple[str, int, int, int]] = []
    for one in pictures:
        if (one["src"] or "").startswith(PAPER_ART):
            continue
        picture = find_picture(by_url, one["src"])
        assert picture is not None, f"no shape fact for {one['src'][-40:]}"
        expected = round(one["w_px"] / shape_ratio(style, picture))
        if abs(one["h_px"] - expected) > 2:
            wrong.append((one["src"][-40:], one["w_px"], one["h_px"], expected))
    assert not wrong, f"{len(wrong)} pictures off their stated shape: {wrong[:2]}"


def test_an_unsized_lead_takes_the_style_shape_on_the_cover_and_the_opener(
    bundles: dict, real_days: list
) -> None:
    """The cover's picture and the opener's are the paths the review caught.

    With the day's pictures stripped of their measured shape and a style that states 3:2, both
    boxes must be 3:2: the style's answer reaches the cover and the lead's head, not only the
    body's blocks.
    """
    day = bundles.get(DAY)
    assert day is not None, f"the corpus does not hold {DAY}"
    lead = day["editorial"]["lead"]
    assert lead is not None
    stale = day["items"][lead]
    assert stale["title"], "the bundle names its items"

    # Rebuild the day with the lead's picture unsized in the facts and the style's row present.
    from app.curated.flow.book import compose

    _name, plan, pool = next(one for one in real_days if one[0] == DAY)
    facts = {
        item.item_id: strip_lead_shape(item) if item.item_id == plan.lead else item for item in pool
    }
    style = _with_unsized_row("3:2")
    composed = compose(style=style, plan=plan, facts=facts, frame_id="a4")
    boxes = [
        primitive
        for page in composed.pages
        for primitive in page.primitives
        if primitive.type == "picture" and not (primitive.src or "").startswith(PAPER_ART)
    ]
    assert boxes, "the day draws pictures"
    targets = [box for box in boxes if box.item_id == plan.lead or box.group_id in (None, "")]
    assert any(box.group_id in (None, "") for box in boxes), "the cover prints its picture"
    assert targets, "the cover's and the opener's pictures print"
    for box in targets:
        assert abs(box.h_px - round(box.w_px * 2 / 3)) <= 2, (box.w_px, box.h_px)
