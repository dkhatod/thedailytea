"""The rundown's remainder on a real day: every unlisted item stays reachable by source.

Moved from `test_curated_furniture.py` (size budget) when r11 Clean changed the source line
to the stated name or literal domain (ADR-0088 amendment 10 §8).

Slow, measured 30 November: this module composes captured days from scratch rather than
reading the station cache, and one warm run costs 220 s (single process, warm corpus).
It runs under `make verify-full` until its fixtures read `real_cache.build_real_bundles`.

"""

from __future__ import annotations

import pytest

from app.curated.contracts.editorial import EditorialPlan
from app.curated.contracts.facts import ItemFacts
from app.curated.flow.book import cuts_for
from app.curated.flow.source_lines import merged_more_entries
from app.curated.styles import load_style

pytestmark = pytest.mark.slow


def _live_panel() -> tuple[str, EditorialPlan, dict[str, ItemFacts]]:
    """The live day's end panel: the printed text and the facts, or nothing without a corpus."""
    from app.curated.flow import book
    from app.curated.probes.review import _real_days

    style = load_style()
    live = next((day for day in _real_days() if day[0].startswith("live")), None)
    if live is None:
        raise RuntimeError("corpus absent")
    _name, plan, pool = live
    facts = {item.item_id: item for item in pool}
    composed = book.compose(
        style=style, plan=plan, facts=facts, cuts=cuts_for(style), frame_id="a4"
    )
    text = " ".join(
        line.text for page in composed.pages for part in page.primitives for line in part.lines
    )
    return text, plan, facts


def test_the_rundown_s_remainder_prints_on_a_real_day() -> None:
    """`rundown_more`: 259 items on live-2026-11-16 print nowhere unless the end panel says so.

    The owner's decision (plan §8.0): the rundown keeps the rows the paper can print, then one
    line a source — `BBC News, 24 more` — so every item stays reachable. The panel carries them,
    each line grouped by its printed source name (one row for the three AniList feeds).
    """
    from app.curated.probes.review import _real_days

    if not any(day[0].startswith("live") for day in _real_days()):
        return  # the open corpus is private and absent
    text, plan, facts = _live_panel()
    assert plan.rundown_more, "the day states the items the rundown did not list"
    # AD Keep2 M1: feeds that state one printed name share one row and one summed count.
    for entry in merged_more_entries(plan.rundown_more, facts):
        # Owner decision 59 (25 November 2026): a domain beats nothing. Only `omitted` prints
        # no row; the stated name, the plugin's own label and the literal host all print.
        fact = next(
            (
                facts[item_id]
                for item_id in entry.item_ids
                if item_id in facts and facts[item_id].source_name
            ),
            None,
        )
        if fact is None or fact.source_name_kind == "omitted":
            continue
        assert f"{fact.source_name}, {entry.count} more" in text, fact.source_name


def test_a_source_that_states_only_a_domain_still_names_its_row() -> None:
    """Owner decision 59: the live day keeps the four rows that name a host, and no more.

    These rows were the finding that ended Facts-keep F1: dropping them lost the reader's
    only pointer to 22 items. The host is the source's own statement (ADR-0095), so the row
    prints `theverge.com, 10 more` and never a name the paper invented.
    """
    from app.curated.probes.review import _real_days

    if not any(day[0].startswith("live") for day in _real_days()):
        return  # the open corpus is private and absent
    text, plan, facts = _live_panel()
    hosts = sorted(
        f"{facts[item_ids[0]].source_name}, {entry.count} more"
        for entry in plan.rundown_more
        if (item_ids := [one for one in entry.item_ids if one in facts])
        and facts[item_ids[0]].source_name_kind == "domain"
    )
    # Amendment 13 §3/§7: a cut that cannot be seated leaves the item a row, so the
    # edition features fewer items and four more Verge stories stay in More. Decision 59
    # still requires the host to name its row; only the count changes.
    assert "theverge.com, 14 more" in hosts, hosts
    for row in hosts:
        assert row in text, row


def test_the_phone_back_cover_keeps_air_between_its_head_and_its_first_source_row() -> None:
    """AD Keep2 M2: a remainder row is not a third line of the head's deck.

    The back form gives the rows 24 px of air below the head. Keep2 briefly spent that
    air on the folio; the room now comes from the rows that M1 merges instead.
    """
    from app.curated.flow import book
    from app.curated.probes.review import _real_days

    live = next((day for day in _real_days() if day[0].startswith("live")), None)
    if live is None:
        return  # the open corpus is private and absent
    _name, plan, pool = live
    composed = book.compose(
        style=load_style(),
        plan=plan,
        facts={item.item_id: item for item in pool},
        cuts=cuts_for(load_style()),
        frame_id="phone",
    )
    page = next(
        page
        for page in composed.pages
        if any(str(part.group_id or "").startswith("rundown:more:") for part in page.primitives)
    )
    rows = [
        part
        for part in page.primitives
        if str(part.group_id or "").startswith("rundown:more:")
        and part.type == "text"
        and part.lines
    ]
    first_y = min(row.y_px for row in rows)
    head = [
        part for part in page.primitives if part.role in ("title", "deck") and part.y_px < first_y
    ]
    assert head
    gap = first_y - max(part.y_px + part.h_px for part in head)
    assert gap >= 24, gap


def test_the_phone_back_cover_keeps_its_last_source_row_clear_of_the_folio() -> None:
    """Decision 59's 19 rows must not run into the folio on the one-column phone back (AD Keep2).

    The a4 back sets the rows in two levels; the phone has one 342 px column and cannot split
    a host name across two. The rows may be closer together, but the paper's own number must
    stay readable. Ids only: no source text or item content leaves the process.
    """
    from app.curated.flow import book
    from app.curated.probes.review import _real_days

    live = next((day for day in _real_days() if day[0].startswith("live")), None)
    if live is None:
        return  # the open corpus is private and absent
    _name, plan, pool = live
    style = load_style()
    composed = book.compose(
        style=style,
        plan=plan,
        facts={item.item_id: item for item in pool},
        cuts=cuts_for(style),
        frame_id="phone",
    )
    pages = [
        page
        for page in composed.pages
        if any(str(part.group_id).startswith("rundown:more:") for part in page.primitives)
    ]
    assert pages, "the live phone paper prints its source rows"
    for page in pages:
        folios = [part for part in page.primitives if part.role == "folio"]
        rows = [
            part
            for part in page.primitives
            if part.type == "text" and str(part.group_id).startswith("rundown:more:")
        ]
        assert folios and rows
        for row in rows:
            for folio in folios:
                overlap = (
                    row.x_px < folio.x_px + folio.w_px
                    and folio.x_px < row.x_px + row.w_px
                    and row.y_px < folio.y_px + folio.h_px
                    and folio.y_px < row.y_px + row.h_px
                )
                assert not overlap, "a source row runs into the paper's folio"
