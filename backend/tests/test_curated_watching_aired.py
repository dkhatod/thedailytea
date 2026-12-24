"""D17 (1) and (4): Watching prints what aired, and the route seeds per desk.

The policy is `docs/composition-engine-decisions.md` §13 "Watching prints what aired" and
`harness-local/agent-workflow/DECISIONS-LOG.md` D17 (1 Dec 2026):

1. On the Watching desk an episode that aired by the morning outranks a show card.
   Several episodes of one show since the last edition group into ONE entry, and the
   entry states its episode range.
2. The route seeds per desk: one `RouteDecision` per desk, and the edition's
   incumbent is the seed of the desk that prints the most items — never
   `decisions[0]`, which handed the whole paper to whichever route the style
   happened to list first.

The real-day falsifier is `REAL-DAY-WATCHING.md`: on 1 December 2026 the six aired
episodes (Apothecary Diaries S3 E7-E9, Black Clover S2 E7-E9) printed nowhere.
"""

from __future__ import annotations

from datetime import date
from pathlib import Path

import pytest

from app.curated.contracts.body_cut import HOUSE_RULE
from app.curated.editor.batches import aired_by, group_batches, morning
from app.curated.editor.edition_plan import make_plan
from app.curated.editor.form_direction import printed_items
from app.curated.editor.route import seed_decision, seed_decisions, select_routes
from app.curated.styles import load_style
from tests.curated_editor_fixtures import WHEN, edition, facts

NIGHTLY = Path(__file__).resolve().parents[2] / "harness-local" / "corpus" / "nightly"


def _episode(number: int, *, day: date, series: str = "A Show", series_id: str = "anilist:1"):
    """One aired episode of a show, as AniList states it: a number and an aired instant."""
    item = facts(
        f"ep{number}",
        kind="episode",
        title=f"{series}: Episode {number}",
        series=series,
        series_id=series_id,
        episode=number,
        minutes=0,
        words=0,
        published=WHEN,
    )
    return item


def _aired_at(item, when):
    """The same episode, stating an aired instant (the fact the band reads)."""
    from app.curated.contracts.facts import When

    return item.model_copy(update={"when": When(at=when, kind="airs")})


# --- the fact rule -------------------------------------------------------------------


def test_an_episode_airing_after_the_morning_is_not_aired() -> None:
    """The morning is the edition's own cut: an episode later today has not aired."""
    day = date(2026, 12, 1)
    from datetime import datetime
    from zoneinfo import ZoneInfo

    later = datetime(2026, 12, 1, 21, 0, tzinfo=ZoneInfo("Europe/London"))
    earlier = datetime(2026, 11, 27, 14, 0, tzinfo=ZoneInfo("UTC"))
    show = "Black Clover Season 2"
    item = _episode(9, day=day, series=show, series_id="anilist:195604")
    assert aired_by(_aired_at(item, earlier), day) is True
    assert aired_by(_aired_at(item, later), day) is False
    assert morning(day).hour == 6 and morning(day).minute == 30


def test_one_show_since_the_last_edition_is_one_entry_with_its_range() -> None:
    """E7, E8 and E9 of one show are one entry that states 7-9, not three entries."""
    day = date(2026, 12, 1)
    from datetime import datetime
    from zoneinfo import ZoneInfo

    show = "The Apothecary Diaries Season 3"
    aired = [
        _aired_at(
            _episode(number, day=day, series=show, series_id="anilist:195516"),
            datetime(2026, 11, 13 + 7 * (number - 7), 14, 0, tzinfo=ZoneInfo("UTC")),
        )
        for number in (7, 8, 9)
    ]
    bands = group_batches(aired, day=day, window_days=None)
    assert len(bands) == 1, [band.entry_id for band in bands]
    band = bands[0]
    assert band.batch is not None
    assert (band.batch.first, band.batch.last, band.batch.count) == (7, 9, 3)
    assert band.batch.item_ids == ("ep7", "ep8", "ep9")


def test_the_release_window_still_bounds_a_band_when_it_is_stated() -> None:
    """The plugin's 7-day window stays the default: an old episode cannot reopen a band."""
    day = date(2026, 12, 1)
    from datetime import datetime
    from zoneinfo import ZoneInfo

    show = "The Apothecary Diaries Season 3"
    aired = [
        _aired_at(
            _episode(number, day=day, series=show, series_id="anilist:195516"),
            datetime(2026, 11, 13 + 7 * (number - 7), 14, 0, tzinfo=ZoneInfo("UTC")),
        )
        for number in (7, 8, 9)
    ]
    bands = group_batches(aired, day=day)
    assert len(bands) == 1
    assert bands[0].batch is not None and bands[0].batch.count == 1


# --- the desk and the paper ----------------------------------------------------------


def test_an_aired_episode_keeps_its_row_in_a_full_rundown() -> None:
    """D17 (1): the aired episode holds a row that the cap gives to a show card.

    Two-sided on purpose: the aired episode and a video of the same age carry the same
    weight (zero on this day), so the test fails if every weightless item is kept, and it
    fails if the rule is removed.
    """
    from datetime import datetime
    from zoneinfo import ZoneInfo

    day = date(2026, 12, 1)
    aired_at = datetime(2026, 11, 13, 14, 0, tzinfo=ZoneInfo("UTC"))
    cards = [
        facts(f"card{n}", kind="article", title=f"Show card {n}", minutes=1, words=60)
        for n in range(40)
    ]
    episode = _aired_at(
        _episode(7, day=day, series="Black Clover Season 2", series_id="anilist:195604"),
        aired_at,
    )
    video = facts(
        "vid1",
        kind="video",
        title="A video of the same age",
        minutes=3,
        words=0,
        published=aired_at,
    )
    plan = make_plan(
        edition(episode, video, *cards, day=day, source_desks={"src1": "watching"}),
        cut_rule=HOUSE_RULE,
        style=load_style(),
    )
    watching = next(desk for desk in plan.desks if desk.desk_id == "watching")
    assert plan.rundown_more, "the rundown cap is not binding: fix the fixture"
    assert "ep7" in watching.item_ids, "an aired episode was cut from the rundown"
    assert "vid1" not in watching.item_ids, "the rule kept a weightless item that never aired"


def test_the_real_first_of_december_prints_two_aired_shows_on_watching() -> None:
    """The real day's six aired episodes print on Watching as two show entries."""
    corpus = NIGHTLY / "day-2026-12-01.json"
    if not corpus.is_file():
        pytest.skip(f"no nightly corpus day at {corpus}")
    from app.curated.probes import review

    previous = review.MEASURED
    try:
        day = review.one_day_edition("day-2026-12-01", directory=NIGHTLY, desks=True)
    finally:
        review.MEASURED = previous
    by_id = {item.item_id: item for item in day.pool}
    plan = day.plan
    watching = next(desk for desk in plan.desks if desk.desk_id == "watching")
    aired = {item_id for item_id in watching.item_ids if by_id[item_id].kind == "episode"}
    assert len(aired) == 6, (
        f"watching prints {len(aired)} aired episodes; the day holds six: "
        f"{sorted((by_id[i].series, by_id[i].episode) for i in aired)}"
    )
    _items, entries = printed_items(plan, by_id)
    bands = {band.series_id: band for band in entries if band.batch is not None}
    assert set(bands) == {"anilist:195516", "anilist:195604"}, (
        f"bands {sorted(bands, key=str)} — the two shows of the morning"
    )
    for series_id, wanted in (
        ("anilist:195516", (7, 9, 3)),
        ("anilist:195604", (7, 9, 3)),
    ):
        band = bands[series_id].batch
        assert band is not None
        assert (band.first, band.last, band.count) == wanted, (
            f"{series_id}: {band.first}-{band.last} of {band.count}"
        )


def test_the_anime_route_reaches_a_poster_rung_on_the_real_day() -> None:
    """With aired bands printed, the anime route takes its two-show poster rung."""
    corpus = NIGHTLY / "day-2026-12-01.json"
    if not corpus.is_file():
        pytest.skip(f"no nightly corpus day at {corpus}")
    from app.curated.probes import review

    previous = review.MEASURED
    try:
        day = review.one_day_edition("day-2026-12-01", directory=NIGHTLY, desks=True)
    finally:
        review.MEASURED = previous
    style = load_style()
    facts_by_id = {item.item_id: item for item in day.pool}
    items, entries = printed_items(day.plan, facts_by_id)
    decisions = select_routes(
        items,
        entries,
        style=style,
        desk_ids=style.desk_ids(),
        desks={desk.desk_id for desk in day.plan.desks if desk.item_ids},
    )
    anime = [one for one in decisions if one.route.route_id == "anime.grid"]
    assert anime, [one.route.route_id for one in decisions]
    assert anime[0].selection.form == "anime.poster"
    assert anime[0].rung == 1, "two franchices take the two-show rung (watch.diptych)"


def test_the_route_seeds_per_desk_and_the_leads_desk_is_the_incumbent() -> None:
    """D17 (4): one seed per desk; the paper's form is the desk that holds the lead.

    Two-sided: a style that lists the anime route first must not hand the paper to it
    (1 December 2026: the anime form then drew a fifteen-page day on one page and the A4
    frame refused).
    """
    style = load_style()
    story = facts("n1", kind="article", title="A story", minutes=3, words=600)
    show = facts("e1", kind="video", title="A show", minutes=10, words=0)
    show = show.model_copy(update={"shape": "programme", "series_id": None})
    plan = make_plan(
        edition(story, show, source_desks={"src1": "news", "src2": "watching"}),
        cut_rule=HOUSE_RULE,
        style=style,
    )
    by_id = {item.item_id: item for item in (story, show)}
    items, entries = printed_items(plan, by_id)
    decisions = select_routes(
        items,
        entries,
        style=style,
        desk_ids=style.desk_ids(),
        desks={desk.desk_id for desk in plan.desks if desk.item_ids},
    )
    printed_by_desk = {desk.desk_id: len(desk.item_ids) for desk in plan.desks}
    per_desk = seed_decisions(decisions, printed_by_desk=printed_by_desk)
    assert len({one.route.desk_id for one in per_desk}) == len(per_desk)
    lead_desk = next((desk.desk_id for desk in plan.desks if desk.lead == plan.lead), None)
    incumbent = seed_decision(
        decisions,
        style=style,
        lead_desk=lead_desk,
        printed_by_desk=printed_by_desk,
        departments=sum(1 for desk in plan.desks if desk.item_ids),
    )
    assert incumbent is not None
    assert incumbent.route.route_id == "news.front", (
        "the lead's desk owns the paper's form, whatever order the style lists its routes in"
    )
    assert plan.art.route is not None and plan.art.route.route_id == "news.front"
