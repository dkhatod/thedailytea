"""Every picture a real day draws has the shape something states (page kit §5a).

A real day's pictures often state no size at all, and the manager's review of heavy-2026-11-14
found the lead's opener drawn square while the style's row for an unsized picture said 3:2:
a path that asked the facts for the shape instead of the style. These tests read a real day's
*bundle* - the cover, the opener, the body, the notices, both frames - and ask the same
question of every picture primitive: is this box the shape the style states?

The corpus is private and optional: without it the tests skip, and the flow's own tests still
pin the rule (test_curated_sections.py's `unsized` cases).
"""

from __future__ import annotations

import pytest

from app.curated.contracts.facts import ItemFacts, Picture
from app.curated.contracts.picture_facts import PictureCapacity, of
from app.curated.contracts.style import PictureStretch, Style
from app.curated.dev.review import CORPUS, build_real_bundles
from app.curated.flow.picture_width import aspect_of
from app.curated.styles import load_style

PAPER_ART = "data:image/svg+xml"

#: The day the manager reviewed, which has pictures with and without facts' shapes.
DAY = "heavy-2026-11-14"

#: The day whose cover and opener drew the same still (the owner's review, 16 November).
DAY_WATCHING = "watching-2026-11-15"

pytestmark = pytest.mark.skipif(not CORPUS.is_dir(), reason="the private corpus is not here")


@pytest.fixture(scope="module")
def bundles() -> dict[str, dict]:
    """The real bundles, composed and copied once for the whole module.

    Every test here reads this snapshot. A test that edits one must copy it first.
    """
    return build_real_bundles()


@pytest.fixture(scope="module")
def real_days() -> list:
    """The captured legacy days and their facts, read once for the whole module.

    The tests read the plans and pool; the unsized case copies the facts it changes.
    """
    from app.curated.dev.review import _real_days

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


def _pictures(bundle: dict) -> list[dict]:
    """Every picture primitive in every frame of one bundle."""
    return [
        primitive
        for frame in bundle["frames"]
        if frame["plan"] is not None
        for page in frame["plan"]["pages"]
        for primitive in page["primitives"]
        if primitive["type"] == "picture"
    ]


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


def _by_address(pool) -> dict[str, Picture]:
    out: dict[str, Picture] = {}
    for item in pool:
        pictures = [item.picture, *(block.picture for block in item.body if block.kind == "image")]
        for picture in pictures:
            if picture is None or not picture.url:
                continue
            out[picture.url] = picture
            for rendition in of(picture).renditions:
                out[rendition.url] = picture
    return out


def _unsized(picture: Picture) -> Picture:
    return picture.model_copy(
        update={"facts": picture.facts.model_copy(update={"capacity": PictureCapacity()})}
    )


def _strip_lead_shape(item: ItemFacts) -> ItemFacts:
    updates: dict[str, object] = {}
    if item.picture is not None:
        updates["picture"] = _unsized(item.picture)
    body = [
        block.model_copy(update={"picture": _unsized(block.picture)})
        if block.kind == "image" and block.picture is not None
        else block
        for block in item.body
    ]
    return item.model_copy(update={**updates, "body": body})


def _addresses(facts) -> dict[str, set[str]]:
    """Every picture address the facts state, by item: its own, its stated forms, its body's.

    A picture's facts state more than one address: the one the payload named (`Picture.url`) and
    the forms the source publishes for the same shot (`PictureFacts.renditions`, derived from that
    address by the host's own row in `contracts/rendition_rules.json`). The composer prints the
    form the box needs — measured on `fullstory-2026-11-16`, `ff2666f9` prints `sddefault` while the
    payload names `hqdefault` — so the item's own addresses are the set, not the one address. The
    form really exists: a HEAD of `https://i3.ytimg.com/vi/JbD5kXOxK4I/{mq,hq,sd,maxres}default.jpg`
    answers 200, 200, 200, 200 (4.9/9.5/30/57 KB), and the payload states that host and video id.
    An address outside this set is still an invention, and the test still fails on it.
    """
    out: dict[str, set[str]] = {}
    for item in facts:
        urls: set[str] = set()
        if item.picture is not None:
            urls |= {item.picture.url} if item.picture.url else set()
            urls |= {one.url for one in of(item.picture).renditions}
        for block in item.body:
            if block.kind != "image" or block.picture is None:
                continue
            if block.picture.url:
                urls.add(block.picture.url)
            urls |= {one.url for one in of(block.picture).renditions}
        out[item.item_id] = urls
    return out


def test_every_picture_names_the_item_whose_picture_it_is(bundles: dict, real_days: list) -> None:
    """§2.10: a picture primitive says whose picture it prints, and it is that item's.

    A picture without the field borrows the page's item (the inspector showed a Verge image
    under a YouTube item's name), and the cover's list and a notice's still carried none at all.
    Every picture in both frames of every day must name an item, and its `src` must be one of
    that item's own addresses. The pair is taken per day: two captured days can hold the same
    item id with different payloads, so a day is judged against its own pool.
    """
    for name, _plan, pool in real_days:
        buckets = _addresses(pool)
        bundle = bundles.get(name)
        assert bundle is not None, f"no bundle for {name}"
        for frame in bundle["frames"]:
            if frame["plan"] is None:
                continue
            for page in frame["plan"]["pages"]:
                for one in page["primitives"]:
                    if one["type"] != "picture" or not one["src"]:
                        continue
                    if one["src"].startswith(PAPER_ART):
                        continue
                    owner = one.get("picture_item_id")
                    assert owner, f"{name}/{frame['frame']['frame_id']} p{page['n']}: no owner"
                    assert owner in buckets, f"{name}: the owner {owner} has no facts"
                    assert one["src"] in buckets[owner], (
                        f"{name} p{page['n']}: {one['src'][-40:]} is not {owner[:8]}'s picture"
                    )


def test_a_real_day_draws_its_pictures_at_the_shape_the_style_states(
    bundles: dict, real_days: list
) -> None:
    """Every picture box matches its own shape fact, or the style's for an unsized picture."""
    style = load_style()
    bundle = bundles.get(DAY)
    assert bundle is not None, f"the corpus does not hold {DAY}"
    pool = next(one[2] for one in real_days if one[0] == DAY)
    by_url = _by_address(pool)
    pictures = _pictures(bundle)
    assert pictures, "the day draws pictures"
    wrong: list[tuple[str, int, int, int]] = []
    for one in pictures:
        if (one["src"] or "").startswith(PAPER_ART):
            continue
        picture = by_url.get(one["src"])
        assert picture is not None, f"no shape fact for {one['src'][-40:]}"
        across, down = (int(side) for side in aspect_of(style, picture).split(":"))
        expected = round(one["w_px"] * down / across)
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
        item.item_id: _strip_lead_shape(item) if item.item_id == plan.lead else item
        for item in pool
    }
    style = _with_unsized_row("3:2")
    composed = compose(style=style, plan=plan, facts=facts, frame_id="a4")
    boxes = [
        primitive
        for page in composed.pages
        for primitive in page.primitives
        if primitive.type == "picture"
    ]
    assert boxes, "the day draws pictures"
    targets = [
        box
        for box in boxes
        if box.item_id == plan.lead or box.group_id in (None, "")
    ]
    assert any(box.group_id in (None, "") for box in boxes), "the cover prints its picture"
    assert targets, "the cover's and the opener's pictures print"
    for box in targets:
        assert abs(box.h_px - round(box.w_px * 2 / 3)) <= 2, (box.w_px, box.h_px)
