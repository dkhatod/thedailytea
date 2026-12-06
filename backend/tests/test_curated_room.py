"""A followed topic prints as a room: the headline leads, breadth is a counted gauge (DK0554).

The wire's stories carry a title, a summary and the outlets that filed each one. The room form
negotiates with that material (ADR-0121): the lead's breadth picks the tier (how large the
headline sets), the page keeps the blocks that fit and says which it dropped. Each test states
one rule:

- the `world` desk prints a room page, and the lead's gauge holds one tick per outlet;
- a busy night and a quiet night print different forms (headline size), by data;
- what cannot fit is dropped with a structured reason, never silently;
- a second desk prints a room by data alone (the second-consumer test).
"""

from __future__ import annotations

from app.curated.contracts.shapes import Coverage
from app.curated.flow import book, cuts_for
from app.curated.styles import load_style
from tests.curated_editor_fixtures import edit, edition, facts

TITLES = (
    "Apple glasses are coming together",
    "Ikea launches a sculptural speaker",
    "Postgres extensions arrive in Go",
    "Nvidia faces a reckoning",
    "Google turns to Blue Origin for a rocket",
    "Ars staffers show off home offices",
    "Mercedes unveils a clever driving assist",
    "LG cuts the price of a budget OLED",
    "Air traffic control cannot handle a single shutdown",
    "Science needs a home at Ars",
    "Salon journalism is preserved at last",
    "Meta reconsiders its net zero goal",
    "China tightens export rules on robotics",
    "Cyber Monday deals soften the sting",
)
OUTLETS = ("Reuters", "AP", "BBC", "Al Jazeera", "The Guardian", "CNN", "NPR", "Bloomberg")


def _story(n: int, breadth: int, *, topic: str = "world"):
    one = facts(f"w{n:02d}", title=TITLES[n], source="wire", minutes=None, words=12)
    return one.model_copy(
        update={
            "topics": (topic,),
            "brief": f"A single plain sentence about what happened in the story numbered {n}.",
            "coverage": Coverage(outlets=OUTLETS[:breadth], position=n + 1),
        }
    )


def _paper(style, breadths, *, topic: str = "world", desk: str = "world"):
    pool = [_story(n, b, topic=topic) for n, b in enumerate(breadths)]
    lead = facts("lead", minutes=8, words=1600, source="src1", title="The pier reopens")
    plan = edit(
        edition(lead, *pool, source_desks={"src1": "news", "wire": desk}),
        style=style,
    )
    facts_by_id = {one.item_id: one for one in (lead, *pool)}
    return book.compose(style=style, plan=plan, facts=facts_by_id, cuts=cuts_for(style))


def _room_pages(paper, desk: str = "world"):
    return [page for page in paper.pages if page.desk == desk]


def _texts(page):
    return [line.text for p in page.primitives if p.type == "text" for line in p.lines]


def test_the_world_desk_prints_a_room_and_its_gauge_counts_the_outlets() -> None:
    style = load_style()
    paper = _paper(style, [8, 5, 3, 2, 1])
    pages = _room_pages(paper)
    assert pages, "the world desk claims stories and must print a page"
    page = pages[0]
    assert any("Apple glasses" in text for text in _texts(page))
    gauge = [p for p in page.primitives if (p.group_id or "").endswith("room:gauge")]
    assert len(gauge) == 1
    assert len(gauge[0].shape) == 8, "one tick per outlet that filed the lead"


def _headline_px(page) -> float:
    return next(p.size_px for p in page.primitives if p.slot == "lead")


def test_a_busy_night_and_a_quiet_night_print_different_forms() -> None:
    """The lead's breadth picks the tier: the quiet night sets its headline larger."""
    style = load_style()
    busy = _room_pages(_paper(style, [8, 5, 3, 2]))[0]
    quiet = _room_pages(_paper(style, [2, 1, 1, 1]))[0]
    assert _headline_px(quiet) > _headline_px(busy)
    quiet_page = _room_pages(_paper(style, [2, 1, 1, 1]))[0]
    assert ("room.tier", "quiet") in {(r.code, r.params.get("tier")) for r in quiet_page.reasons}


def test_what_does_not_fit_is_dropped_with_a_reason_and_still_printed_as_a_row() -> None:
    style = load_style()
    breadths = [8, 7, 6, 5, 4, 4, 3, 3, 2, 2, 2, 1, 1, 1]
    paper = _paper(style, breadths)
    cut = [
        one for page in _room_pages(paper) for one in page.reasons if one.code == "room.rows_cut"
    ]
    assert len(cut) == 1
    assert cut[0].params["more"] > 0
    assert cut[0].params["printed"] + cut[0].params["more"] == len(breadths) - 1
    # Nothing the desk claims is lost: the room seats what fits, the rows after it hold the rest.
    printed = {p.item_id for page in _room_pages(paper) for p in page.primitives if p.item_id}
    assert {f"w{n:02d}" for n in range(len(breadths))} <= printed


def test_a_second_desk_prints_a_room_by_data_alone() -> None:
    """The second-consumer test: another topic desk states a room, and no line names it."""
    style = load_style()
    world = next(one for one in style.desks if one.id == "world")
    tech = world.model_copy(
        update={
            "id": "tech",
            "name": "Tech",
            "position": 20,
            "claim": [world.claim[0].model_copy(update={"value": "tech"})],
        }
    )
    other = style.model_copy(update={"desks": (*style.desks, tech)})
    paper = _paper(other, [6, 4, 2], topic="tech", desk="tech")
    pages = _room_pages(paper, "tech")
    assert pages, "a desk that states a room prints one"
    assert any(text == "Tech" for text in _texts(pages[0]))
    assert not _room_pages(paper, "world")


def test_without_tiers_that_reach_the_lead_the_style_is_refused() -> None:
    """The knob test: the tiers are the style's row, and a row that skips 0 is not a style."""
    import pytest
    from pydantic import ValidationError

    from app.curated.contracts.desk_records import RoomSpec

    with pytest.raises(ValidationError):
        RoomSpec.model_validate(
            {"tiers": [{"name": "busy", "min_weight": 8, "headline_type": "a", "row_type": "b"}]}
        )


def test_a_forms_reasons_ride_its_page() -> None:
    """GAP-51: a form's reasons are the page's own choices, so the page states them.

    A loose finding has no page, so the colophon could not say which sheet was lit how. The
    reasons ride `Page.reasons` (where the accent reasons already are), for every form.
    """
    paper = _paper(load_style(), [8, 5, 3, 2, 1])
    page = _room_pages(paper)[0]
    codes = {one.code for one in page.reasons}
    assert {"room.tier", "room.ground"} <= codes
    # Stated once: the page has them, the edition's loose findings do not repeat them.
    assert not {"room.tier", "room.ground"} & {one.code for one in paper.findings}


def test_the_colophon_states_the_room_s_reasons_by_page() -> None:
    """The colophon names the sheet and why: a row per layout reason the style has words for."""
    from app.curated.flow.colophon_facts import _accents, accents_of

    style = load_style()
    paper = _paper(style, [8, 5, 3, 2, 1])
    page = _room_pages(paper)[0]
    rows = _accents(style, accents_of(paper.pages))
    mine = [row for row in rows if row.label == f"p{page.n}"]
    assert any("night" in row.value for row in mine), rows
    assert any("is the ground" in row.value for row in mine), rows
    # A layout reason with no words (the wall's) prints no row: words are the only gate.
    assert not any("room.rows_cut" in row.value for row in rows)


def _ledger_pages(paper, room):
    """The pages after the room that print the desk's stories."""
    return [
        page
        for page in paper.pages
        if page.n > room.n and any((one.item_id or "").startswith("w") for one in page.primitives)
    ]


def test_the_ledger_after_a_room_prints_in_daylight_and_the_knob_turns_it_back() -> None:
    """The stories the room had no room for print on the paper, not the room's dark stock.

    `rows_stock` is the knob: false is daylight, null follows the desk's own stock.
    """
    breadths = [8, 7, 6, 5, 4, 4, 3, 3, 2, 2, 2, 1, 1, 1]
    style = load_style()
    paper = _paper(style, breadths)
    room = _room_pages(paper)[0]
    after = _ledger_pages(paper, room)
    assert room.stock, "the room is not dark"
    assert after, "no ledger page follows the room"
    assert not any(page.stock for page in after), "the ledger prints on the room's dark stock"
    world = next(one for one in style.desks if one.id == "world")
    dark_style = style.model_copy(
        update={
            "desks": tuple(
                one.model_copy(update={"rows_stock": None}) if one is world else one
                for one in style.desks
            )
        }
    )
    dark = _paper(dark_style, breadths)
    assert all(page.stock for page in _ledger_pages(dark, _room_pages(dark)[0])), (
        "knob moved nothing"
    )
