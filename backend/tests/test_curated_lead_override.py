"""Every placement the day emitted can lead its own day.

The lead emitter offers the judge one alternate paper per placement the day chose. Those
placements are not all in the whole day's selection: a desk's own selection ranks a story against
the desk, not against the whole pool, so a desk can give room to a story the day's ten-feature
selection ranks below its cap.

The alternate used to re-derive that story from a **one-item pool**, and a one-item pool states
no source cadence, so a story whose length is unstated and whose date is not fresh has no reason
at all there — the desk selection seats it, the alternate refuses it, and the compose raises:

    EditError: lead override '9a795969-…' is not eligible in this edition

That is what a real reader's 157-source paper did after 26 minutes, three times, so no edition
printed (evidence/press-speed/compose-stages.txt). `tests/curated_fixture/lead-refused-pool.json.gz`
is the twelve real items, minimised from the 3,253-item day, that reproduce it.
"""

from __future__ import annotations

import datetime as dt
import gzip
import json
from pathlib import Path

import pytest

from app.curated.contracts.editorial import Favourites
from app.curated.contracts.facts import ItemFacts
from app.curated.editor.constants import PRESETS
from app.curated.editor.edition_plan import _placements, items_by_id, make_plan, make_plan_set
from app.curated.editor.types import Edition, History
from app.curated.styles import load_style
from tests.curated_editor_fixtures import edition, facts

FIXTURE = Path(__file__).parent / "curated_fixture" / "lead-refused-pool.json.gz"

#: The story the desk selection gave room to and the whole day's selection ranked below its cap.
REFUSED_LEAD = "9a795969-1815-4e0a-9736-72babe1a36f8"


def refused_day() -> Edition:
    """The minimised real day: twelve items of a reader's 3,253, and its own reader state."""
    document = json.loads(gzip.decompress(FIXTURE.read_bytes()))
    history = document["history"]
    featured = history["featured"]
    return Edition(
        edition_id=str(document["edition_id"]),
        date=dt.date.fromisoformat(document["date"]),
        pool=[ItemFacts.model_validate(item) for item in document["pool"]],
        reader_name=str(document["reader_name"]),
        facts_version=str(document["facts_version"]),
        preset=PRESETS["Weekend"],
        favourites=Favourites.model_validate(document["favourites"]),
        history=History(
            featured=set(featured),
            opened=frozenset(history["opened"]),
            series_printed={},
            source_cadence=dict(history.get("source_cadence") or {}),
        ),
        source_desks=document["source_desks"],
        source_treatment=document["source_treatment"],
        desk_rooms=document["desk_rooms"],
        # desk_pages: a lane-only Edition field; its one owner is
        # `book_navigation.desk_pages` (the plan's own), so the fixture's copy is not passed.
    )


def test_a_story_a_desk_admitted_prints_in_the_paper_that_leads_with_it() -> None:
    """The alternate for an emitted lead prints, instead of losing the whole edition."""
    style = load_style()
    day = refused_day()

    plans = make_plan_set(
        day,
        cut_rule=style.body_cut,
        words_per_minute=style.words_per_minute,
        style=style,
    )

    leads = [variant.plan.lead for variant in plans.variants]
    assert REFUSED_LEAD in leads
    assert plans.variants[0].axis == "incumbent"


@pytest.mark.parametrize("sources", (3, 6))
def test_every_emitted_placement_can_lead_its_day(sources: int) -> None:
    """The invariant behind the fix: a placement the day emitted is a lead it can print."""
    style = load_style()
    pool = [
        facts(
            f"i{index:03d}",
            minutes=3 if index % 3 else None,
            words=450,
            source=f"src{index % sources:02d}",
            creator=f"Writer {index % 5}",
            outlet=f"Outlet {index % 7}",
        )
        for index in range(24)
    ]
    day = edition(*pool, source_desks={})

    base = make_plan(
        day, cut_rule=style.body_cut, words_per_minute=style.words_per_minute, style=style
    )
    placements = _placements(base, items_by_id(day))
    assert placements

    for placement in placements:
        alternate = make_plan(
            day,
            cut_rule=style.body_cut,
            words_per_minute=style.words_per_minute,
            style=style,
            lead_override=placement,
        )
        assert alternate.lead == placement.item.item_id
