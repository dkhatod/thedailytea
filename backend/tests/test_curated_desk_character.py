"""A desk's character is its row: a fixture adds an anime subsection and nothing else.

The falsifier for C5's deletion set (L2.9, ADR-0088 amendment 35). The style states a desk
row — its stock, the Look whose palette it takes, the section id its pages state, that its
remainder continues as a list, and the form plane the list prints with — and the same page
code that prints Watching prints the new subsection dark, walled and continued. No engine
line names it: the fixture is rows.

Red at the base: a desk row has no character, so the fixture's pages print on the paper's
stock, state the page's own section and print no list (the 1 Dec cream continuation).
"""

from __future__ import annotations

import copy
from datetime import UTC, date, datetime
from typing import Any

from app.curated.contracts.body_cut import HOUSE_RULE
from app.curated.contracts.facts import Entry
from app.curated.editor.edition_plan import make_plan
from app.curated.flow.plan_assemble import palette_for_look
from app.curated.styles import style_document
from app.services.curated_compose import compose_plans
from tests.curated_editor_fixtures import edition, facts
from tests.curated_picture_fixtures import drawn_picture

#: The Anime desk as a Watching subsection: five values, and the route that draws it.
#: The id is the fixture's own (`anime.sub`), not `anime`: the shipped style holds an Anime desk
#: since ADR-0148, and a fixture that reused the id could not load its own row.
ANIME_DESK = {
    "id": "anime.sub",
    "name": "Anime",
    "format": "watch_grid",
    "position": 9,
    "parent": "watching",
    "claim": [{"path": "facts.kind", "op": "eq", "value": "video"}],
    # The desk's character: its pages' stock, Look, section id, continuation and plane.
    "stock": True,
    "look": "anime",
    "section": "anime.sub",
    "continuation": True,
    "plane": "plane.watch",
}

#: One Look the subsection prints in: the fixture's own palette, not the house's.
ANIME_LOOK = {
    "look_id": "anime",
    "group": "Page",
    "name": "Anime",
    "sentence": "The movement's own dusk.",
    "stock": "#101a36",
    "ink": "#f2eee4",
    "accent": "#f1a143",
    "second": "#3c6ea5",
    "lead": "cover",
}


def _style_with_anime(*character: str) -> Any:
    """The house style plus the Anime row, its Look and a route that draws its desk.

    `character` names the row fields to leave out: the negative control states none of them.
    """
    document = copy.deepcopy(style_document())
    document["looks"].append(ANIME_LOOK)
    # A position the shipped style does not hold, so a section added to the preset can never
    # collide with this fixture and mask the character rule the test is about.
    ANIME_DESK["position"] = max(row["position"] for row in document["desks"]) + 1
    desk = {
        key: value
        for key, value in ANIME_DESK.items()
        if key in {"id", "name", "format", "position", "parent", "claim", *character}
    }
    document["desks"].append(desk)
    route = copy.deepcopy(
        next(row for row in document["form_routes"] if row["route_id"] == "anime.grid")
    )
    route["route_id"] = "anime.sub"
    route["desk_id"] = "anime.sub"
    document["form_routes"].append(route)
    from app.curated.contracts.style import Style

    return Style.model_validate(document)


def _programme(count: int) -> Any:
    """One programme item with `count` aired entries, one per franchise."""
    item = facts("i1", kind="video", title="The Screening Room", minutes=10)
    entries = tuple(
        Entry(
            entry_id=f"anilist:{195604 + index}:{9 + index}",
            series=f"A show {index + 1}",
            series_id=f"anilist:{195604 + index}",
            episode=9 + index,
            of=12,
            airs_at=datetime(2026, 11, 28 + index % 2, 14, 0, tzinfo=UTC),
            picture=drawn_picture(
                url=f"asset://anilist/{195604 + index}-cover.jpg", credit="AniList"
            ),
            colour="#f1a143",
        )
        for index in range(count)
    )
    programme = item.model_copy(
        update={"shape": "programme", "entries": entries, "lead_colour": "#f1a143"}
    )
    card = facts("i2", kind="video", title="The trailer the bands did not print", minutes=3)
    return [programme, card.model_copy(update={"shape": "video"})]


def _paper(style: Any, *, day: date = date(2026, 11, 30)) -> Any:
    """The day composed through the product's own composer, on the fixture style."""
    items = _programme(6)
    plan = make_plan(
        edition(*items, source_desks={"src1": "anime.sub"}, day=day),
        cut_rule=HOUSE_RULE,
        style=style,
    )
    facts_by_id = {item.item_id: item for item in items}
    return compose_plans(style=style, editorial=plan, facts=facts_by_id).lead_frame, plan


def test_an_anime_subsection_prints_dark_walled_and_continued_with_zero_engine_lines() -> None:
    """The fixture's five values are the whole diff: the desk's pages, its wall and its list."""
    style = _style_with_anime("stock", "look", "section", "continuation", "plane")
    paper, plan = _paper(style)
    assert plan.art.route is not None and plan.art.route.desk_id == "anime.sub", (
        "the fixture's own route did not draw the desk"
    )
    pages = [one for one in paper.pages if one.section == "anime.sub"]
    assert len(pages) >= 2, "the desk prints one page only: no wall sheet"
    palette = palette_for_look(style, style.look("anime"))
    for page in pages:
        assert page.stock is True, f"page {page.n} prints on the paper, not the desk's stock"
        assert page.palette == palette, f"page {page.n} does not take the Anime Look"
    # Walled: a page after the lead prints two of the desk's own shows as a wall sheet.
    walled = [
        page
        for page in pages[1:]
        if len(
            {
                one.group_id
                for one in page.primitives
                if str(one.group_id or "").startswith("franchise:")
                and str(one.group_id).endswith(":title")
            }
        )
        >= 2
    ]
    assert walled, "no page prints two shows of the desk's own wall"
    # Continued: the card the bands did not print stands in the desk's numbered list, once.
    titles = [
        line.text
        for page in pages
        for one in page.primitives
        if one.role == "title"
        for line in (one.lines or ())
    ]
    assert titles.count("The trailer the bands did not print") == 1, titles
    # The programme item whose six shows the wall printed does not print a second time.
    assert "The Screening Room" not in titles, titles
    assert any(
        one.code == "continuation.list" and one.params.get("desk") == "anime.sub"
        for one in paper.findings
    )


def test_a_desk_that_states_no_character_prints_on_the_paper() -> None:
    """The empty case: without the row the desk prints light, unnamed and uncontinued."""
    style = _style_with_anime()
    paper, plan = _paper(style)
    assert plan.art.route is not None and plan.art.route.desk_id == "anime.sub"
    pages = [one for one in paper.pages if one.section == "anime.sub"]
    assert pages == [], "a desk that states no section id prints under the page's own section"
    assert not [one for one in paper.findings if one.code == "continuation.list"]
