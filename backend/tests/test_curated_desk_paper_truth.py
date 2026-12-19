"""The desk paper's truth pins: the exact GAP-71/72 days and the cut items in More."""

from __future__ import annotations

import sys
from pathlib import Path

from app.curated.contracts.page_plan import PagePlan
from app.curated.critic import check
from app.curated.critic.rules.base import Context
from app.curated.critic.rules.membership import once
from app.curated.flow import compose
from app.curated.probes import review
from app.curated.probes.review import CORPUS, MEASURED
from app.curated.styles import load_style
from tests.test_curated_more import STYLE as BUSY_STYLE
from tests.test_curated_more import _busy_plan

STYLE = load_style()
ROOT = Path(__file__).resolve().parents[2]
PICTURE_CACHE = ROOT / "harness-local" / "cache" / "edition-reel-pictures"


def _day(name: str):
    day = review.one_day_edition(name, desks=True)
    return day.plan, {item.item_id: item for item in day.pool}


def test_the_gap_days_print_every_desk_item_once_on_the_sheet() -> None:
    for name in ("fullstory-2026-11-16", "live-2026-11-16"):
        plan, by_id = _day(name)
        for frame in ("a4", "phone"):
            paper = compose(style=STYLE, plan=plan, facts=by_id, frame_id=frame)
            assert not once(Context.of(paper, plan, by_id, STYLE)), f"{name}/{frame}"


def _station_frame(name: str, frame_id: str):
    sys.path.insert(0, str(ROOT / "scripts" / "edition_reel"))
    from compose_days import DEFAULT_COMPOSE_CACHE, cached_compose, engine_key, style_sha256

    result = cached_compose(
        name,
        corpus_dir=CORPUS,
        measured_dir=MEASURED,
        engine_sha=engine_key(),
        style_hash=style_sha256(),
        cache_dir=DEFAULT_COMPOSE_CACHE,
        desks=True,
        picture_cache=PICTURE_CACHE,
    )
    frame = next(
        one for one in result["bundle"]["frames"] if one["frame"]["frame_id"] == frame_id
    )
    return PagePlan.model_validate(frame["plan"])


def test_the_fullstory_phone_gap_takes_its_band_from_more_and_strips_the_row() -> None:
    if not CORPUS.is_dir():
        return
    plan, by_id = _day("fullstory-2026-11-16")
    paper = _station_frame("fullstory-2026-11-16", "phone")
    page = next(one for one in paper.pages if one.n == 9)
    bands = [
        one.item_id
        for one in page.primitives
        if (one.group_id or "").startswith("preview:band:") and one.item_id
    ]
    assert bands, "phone p9 fills its foot gap from More"
    labels = [
        one.lines[0].text
        for one in page.primitives
        if one.role == "label" and one.lines
    ]
    assert any(text.startswith("From More") for text in labels), labels
    assert page.slack_px <= 60, page.slack_px
    assert not once(Context.of(paper, plan, by_id, STYLE)), "the banded story prints once"
    more = {
        one.item_id
        for other in paper.pages
        for one in other.primitives
        if (one.group_id or "").startswith("more:") and one.item_id
    }
    assert not (set(bands) & more), (set(bands) & more)
    assert all(
        item not in set(bands)
        for other in paper.pages
        if other.section == "more"
        for item in (*other.rids, *other.refs)
    ), "the stripped More row is gone from More's rids and refs too"
    assert all(
        other.refs[item] == page.n
        for other in paper.pages
        for item in bands
        if item in other.refs
    ), "a remaining reference points to the band's page"
    wide = _station_frame("fullstory-2026-11-16", "a4")
    wide_bands = [
        (one.n, one.slack_px)
        for one in wide.pages
        if any((part.group_id or "").startswith("preview:band:") for part in one.primitives)
    ]
    assert wide_bands, "a4 also fills its real gap from More"
    assert min(slack for _, slack in wide_bands) <= 60, wide_bands
    assert not once(Context.of(wide, plan, by_id, STYLE)), "a4 also prints each story once"


def test_the_sitting_days_do_not_print_more_than_their_sitting() -> None:
    for name in ("live-2026-11-28-events", "live-2026-11-28"):
        plan, by_id = _day(name)
        paper = compose(style=STYLE, plan=plan, facts=by_id, frame_id="a4")
        assert not [
            row for row in check(paper, plan, by_id, STYLE) if row.code == "length.over_sitting"
        ], name


def test_a_briefings_cut_stories_wait_in_more_with_handles() -> None:
    plan, facts = _busy_plan()
    paper = compose(style=BUSY_STYLE, plan=plan, facts=facts)
    handles = {
        part.item_id
        for page in paper.pages
        for part in page.primitives
        if (part.group_id or "").startswith("more:desk:") and part.role == "title"
    }
    left = set(plan.ledger.numbers["desk.news.left"].item_ids)
    assert left and handles & left
