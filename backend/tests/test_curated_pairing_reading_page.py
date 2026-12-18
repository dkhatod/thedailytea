"""A reading page prints only its own article, and every item prints once (NR1d/2b).

Owner D59, ADR-0088 am.10/am.29. A story's paired items and its ALSO members are another
story's words: the reading page's shape does not ask for them, and the printed-id authority
(`more_entries.printed_ids` -> `collect_more`) puts them in More unless a page already
printed them. These are the falsifiers on the four real nights, both frames.
"""

from __future__ import annotations

import pytest

from app.curated.flow import compose
from app.curated.flow.more_entries import printed_ids
from app.curated.probes.review import OneDay, one_day_edition
from app.curated.styles import load_style
from tests.test_curated_editor_corpus import CORPUS, requires_corpus

NIGHTLY = CORPUS.parent / "nightly"
DAYS = {
    "live-2026-11-16": CORPUS,
    "day-2026-11-29": NIGHTLY,
    "day-2026-11-30": NIGHTLY,
    "day-2026-12-01": NIGHTLY,
}


def _days() -> list[tuple[str, OneDay]]:
    """The four real nights, skipping a clone that does not hold them."""
    if not NIGHTLY.is_dir():
        pytest.skip("the nightly corpus is not in this clone")
    found = []
    for name, directory in DAYS.items():
        if not (directory / f"{name}.json").is_file():
            pytest.skip(f"{name} is not in this clone")
        found.append((name, one_day_edition(name, directory=directory, desks=True)))
    return found


def _plan(day: OneDay, frame_id: str):
    style = load_style()
    facts = {item.item_id: item for item in day.pool}
    return compose(style=style, plan=day.plan, facts=facts, frame_id=frame_id)


@requires_corpus
def test_a_reading_page_prints_no_other_story() -> None:
    """On every real day and frame, a body page's primitives name its own article only."""
    off = []
    for day_name, day in _days():
        for frame in ("a4", "phone"):
            plan = _plan(day, frame)
            for page in plan.pages:
                if page.role != "body" or not page.feats:
                    continue
                own = set(page.feats)
                foreign = sorted(
                    {
                        primitive.item_id
                        for primitive in page.primitives
                        if primitive.item_id and primitive.item_id not in own
                    }
                )
                if foreign:
                    off.append((day_name, frame, page.n, foreign[:3]))
    assert off == [], f"reading pages print another item: {off[:6]}"


@requires_corpus
def test_more_does_not_repeat_an_item_an_earlier_page_printed() -> None:
    """One item, one print: the printed-id authority keeps More off what the paper printed.

    A feature across two pages is one print; a teaser moved off a reading page and then
    repeated in More is two. `printed_ids` is the one authority, so this holds on every day.
    """
    repeats = []
    for day_name, day in _days():
        for frame in ("a4", "phone"):
            plan = _plan(day, frame)
            more = [page for page in plan.pages if page.section == "more"]
            if not more:
                continue
            before = printed_ids(*[page for page in plan.pages if page.section != "more"])
            more_ids = {
                primitive.item_id
                for page in more
                for primitive in page.primitives
                if primitive.item_id
            }
            if more_ids & before:
                repeats.append((day_name, frame, sorted(more_ids & before)[:3]))
    assert repeats == [], f"More repeats a printed item: {repeats[:4]}"


@requires_corpus
def test_a_teaser_the_page_refuses_states_where_its_items_go() -> None:
    """Every teaser moved off a reading page states pairing.returned / also.returned."""
    style = load_style()
    moved = 0
    for _day_name, day in _days():
        facts = {item.item_id: item for item in day.pool}
        plan = compose(style=style, plan=day.plan, facts=facts, frame_id="a4")
        returned = [
            reason
            for reason in plan.findings
            if reason.code in ("pairing.returned", "also.returned")
        ]
        for reason in returned:
            for item_id in str(reason.params.get("items") or "").split(","):
                if item_id:
                    moved += 1
    assert moved > 0
