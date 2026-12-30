"""FormRoute lane 4: the editor selects the Anime route on a real programme day.

Red at lane 3: no plan carries a selected route, no rung is chosen from style data,
and a style still names the crossing instance instead of the role it allows to cross.
The fixtures use real AniList ids and titles from the saved
`harness-local/corpus/real/watching-2026-11-28.json` corpus;
the counts at 1/2/5/9/13 are the material, not a fixed slot quota.
"""

from __future__ import annotations

from datetime import UTC, date, datetime
from typing import Any

import pytest
from pydantic import ValidationError

from app.curated.contracts.body_cut import HOUSE_RULE
from app.curated.contracts.facts import Entry, ItemFacts
from app.curated.contracts.form_route import FormIds
from app.curated.contracts.picture_facts import PictureCapacity
from app.curated.contracts.style import Style
from app.curated.editor.edition_plan import make_plan
from app.curated.styles import load_style, style_document
from tests.curated_editor_fixtures import edition, facts
from tests.curated_picture_fixtures import stated_picture

MEDIA_ID = 195604
TITLE = "Black Clover Season 2"


def _entries(count: int, *, episodes: bool = True) -> tuple[Entry, ...]:
    rows: list[Entry] = []
    for index in range(count):
        episode = 9 + index if episodes else None
        rows.append(
            Entry(
                entry_id=f"anilist:{MEDIA_ID + index}:{episode if episode is not None else index}",
                series=f"{TITLE} {index + 1}",
                series_id=f"anilist:{MEDIA_ID + index}",
                episode=episode,
                of=51 if episode is not None else None,
                airs_at=datetime(2026, 11, 28 + index % 2, 14, 0, tzinfo=UTC),
                picture=(
                    stated_picture(
                        url=f"https://s4.anilist.co/bx{MEDIA_ID + index}-{index}.jpg",
                        credit="AniList",
                        capacity=PictureCapacity(focus=(0.5, 0.4)),
                    )
                    if index % 2 == 0
                    else None
                ),
                colour="#f1a143" if index % 2 == 0 else None,
            )
        )
    return tuple(rows)


def _programme(
    count: int, *, style: Any = None, episodes: bool = True
) -> tuple[Any, dict[str, ItemFacts]]:
    item = facts("i1", kind="video", title=f"{TITLE}: Episode {9 + count}", minutes=10)
    item = item.model_copy(
        update={
            "shape": "programme",
            "entries": _entries(count, episodes=episodes),
            "lead_colour": "#f1a143",
        }
    )
    # The entries aired on 28 and 29 Nov; on the fixture's default day they are
    # future bands and `printed_items` withholds them. State the day they aired.
    plan = make_plan(
        edition(item, source_desks={"src1": "anime"}, day=date(2026, 11, 30)),
        cut_rule=HOUSE_RULE,
        style=load_style() if style is None else style,
    )
    return plan, {"i1": item}


def _selection(plan: Any) -> Any:
    route = getattr(plan.art, "route", None)
    assert route is not None, "the editor emitted no selected route on a programme day"
    return route


def _reason(route: Any, code: str) -> Any:
    return next(reason for reason in route.reasons if reason.code == code)


def test_anime_route_is_selected_and_emitted_with_its_reasons() -> None:
    """A real programme day carries the style's route, its slots and its two decisions."""
    plan, _ = _programme(2)
    style = load_style()
    route = _selection(plan)
    assert route.route_id == style.form_routes[0].route_id
    assert route.route_id == "anime.grid"
    assert route.desk_id == "anime"
    assert route.shape == "programme"
    assert route.head_block == style.form_routes[0].head_block
    assert route.slots == style.form_routes[0].slots
    assert [reason.code for reason in route.reasons] == ["route.selected", "route.rung"]
    assert _reason(route, "route.selected").params["form"] == route.form
    assert _reason(route, "route.rung").params["n"] == 2
    assert _reason(route, "route.selected").params["head_block"] == route.head_block
    assert _reason(route, "route.rung").params["sort"] == ",".join(route.band_sort)
    assert plan.art.forms[0].route_id == route.route_id


def _rung_for(count: int) -> int:
    """The rung the style's own ranges give a day of `count` entries."""
    rungs = load_style().form_routes[0].rungs
    return next(
        index
        for index, rung in enumerate(rungs)
        if rung.min_entries <= count and (rung.max_entries is None or count <= rung.max_entries)
    )


@pytest.mark.parametrize("count", [1, 2, 5, 9, 13])
def test_each_entry_count_chooses_its_rung_from_style_data(count: int) -> None:
    """No Python quota: the style's ranges, forms and floors decide every count."""
    plan, _ = _programme(count)
    style = load_style()
    rung = _rung_for(count)
    stated = style.form_routes[0].rungs[rung]
    route = _selection(plan)
    assert route.rung == rung
    assert route.form == stated.form
    assert route.floor_px == stated.floor_px
    assert route.band_sort == stated.band_sort
    assert route.entries == count
    assert plan.art.forms[0].form == stated.form
    reason = _reason(route, "route.rung")
    assert reason.params["n"] == count
    assert reason.params["form"] == stated.form


def test_one_and_thirteen_entries_draw_different_structures() -> None:
    """North star: a thin band and a crowded band are not one squeezed template."""
    thin = _selection(_programme(1)[0])
    thick = _selection(_programme(13)[0])
    assert thin.form != thick.form
    assert thin.floor_px != thick.floor_px
    assert thin.band_sort != thick.band_sort
    assert _reason(thin, "route.rung").params != _reason(thick, "route.rung").params


def test_moving_a_rung_boundary_in_style_moves_the_choice() -> None:
    """The boundary is data: the same five entries land in another rung when it moves."""
    document = style_document()
    document["form_routes"][0]["rungs"] = [
        {
            "min_entries": 1,
            "max_entries": None,
            "form": load_style().form_routes[0].rungs[0].form,
            "floor_px": {"band": 210, "title": 19},
            "band_sort": ["entry.airs_at"],
        }
    ]
    moved = make_plan(
        edition(
            facts("i1", kind="video", title=TITLE, minutes=10).model_copy(
                update={"shape": "programme", "entries": _entries(5)}
            ),
            source_desks={"src1": "anime"},
            day=date(2026, 11, 30),
        ),
        cut_rule=HOUSE_RULE,
        style=Style.model_validate(document),
    )
    route = _selection(moved)
    assert route.rung == 0
    assert route.form == load_style().form_routes[0].rungs[0].form


def test_a_day_with_no_route_keeps_todays_paper() -> None:
    """A desk the style does not route keeps its paper, art extension and all.

    The control is a style that states no route at all: ADR-0100 refuses a desk plan made
    without the style's section records, so "today's paper" is a plan made with the style,
    and the only difference the routes may make is the record they add.
    """
    item = facts("i1", kind="article", title="A council votes on the library", minutes=10)
    document = style_document()
    document["form_routes"] = []
    document["form_recipes"] = {}
    for desk in document["desks"]:
        # A desk row may name a route (the practical desk's board); with none stated it cannot.
        desk["form_routes"] = []
    routeless = Style.model_validate(document)
    plain = make_plan(
        edition(item, source_desks={"src1": "local"}), cut_rule=HOUSE_RULE, style=routeless
    )
    styled = make_plan(
        edition(item, source_desks={"src1": "local"}),
        cut_rule=HOUSE_RULE,
        style=load_style(),
    )
    assert getattr(styled.art, "route", None) is None
    assert styled.art.forms == ()
    # The one difference a route makes to an unseated shape is that the paper states the
    # limit (`route.fallback`) instead of staying silent; every other record is unchanged.
    assert styled.art.fallback is not None
    assert styled.art.fallback.code == "route.fallback"
    assert styled.art.model_copy(update={"fallback": None}) == plain.art


def test_a_programme_with_no_stated_entries_keeps_todays_paper() -> None:
    """An empty band is absent, not a present fact with a zero count."""
    plan = _programme(0)[0]
    assert getattr(plan.art, "route", None) is None
    assert plan.art.forms == ()


def test_the_validator_runs_on_the_production_path() -> None:
    """A route the style cannot honour is refused before any form is emitted."""
    from app.curated.contracts.form_route import FormRouteError

    document = style_document()
    document["form_routes"][0]["desk_id"] = "not_a_desk"
    style = Style.model_validate(document)
    with pytest.raises(FormRouteError) as caught:
        _programme(2, style=style)
    assert caught.value.code == "route.unknown_desk"
    assert caught.value.params["desk_id"] == "not_a_desk"


def test_style_names_a_crossing_role_and_editor_selects_the_instance() -> None:
    """The token says `numeral`; the editor picks the newest stated episode to cross."""
    style = load_style()
    token = style.tokens.form.root["plane.watch"].cross
    assert token is not None
    assert token.element == "numeral", "a style names a role, never an instance"
    plan, _ = _programme(3)
    cross = plan.art.forms[0].plane.cross
    assert cross is not None
    assert getattr(cross, "role", None) == "numeral"
    assert cross.element == "episode.numeral"
    reason = next(r for r in plan.art.forms[0].reasons if r.code == "art.form_plane")
    assert reason.params["role"] == "numeral"
    assert reason.params["entry_id"] == _entries(3)[-1].entry_id
    assert reason.params["element"] == "episode.numeral"


def test_no_stated_episode_does_not_invent_a_crossing_instance() -> None:
    """A numeral role with no stated episode crosses the title, and the reason says so."""
    plan, _ = _programme(2, episodes=False)
    cross = plan.art.forms[0].plane.cross
    assert cross is not None
    assert getattr(cross, "role", None) == "numeral"
    assert cross.element == "title"
    reason = next(r for r in plan.art.forms[0].reasons if r.code == "art.form_plane")
    assert reason.params["entry_id"] == "none"


def test_a_style_token_naming_an_instance_is_refused() -> None:
    """Positive control: crossing selection is the editor's, not the token's."""
    document = style_document()
    values = {
        name: value.model_dump(by_alias=True) if hasattr(value, "model_dump") else dict(value)
        for name, value in document["tokens"]["form"].root.items()
    }
    values["plane.watch"]["cross"]["element"] = "episode.numeral"
    with pytest.raises((ValidationError, ValueError)) as caught:
        document["tokens"]["form"] = FormIds.model_validate(values)
        Style.model_validate(document)
    assert "cross" in str(caught.value).lower()


def test_emitted_route_reasons_bind_to_style_sentences() -> None:
    """A reason that cannot print its sentence is not a decision the reader can audit."""
    import re

    plan, _ = _programme(13)
    style = load_style()
    for reason in _selection(plan).reasons:
        says = style.reason_text[reason.code].says
        names = re.findall(r"\{([a-z_]+)\}", says)
        assert all(name in reason.params for name in names), (reason.code, names)
        for name, value in reason.params.items():
            says = says.replace("{" + name + "}", str(value))
        assert "{" not in says
    # Keep the copy honest: a test must not mutate the cached style document.
    assert load_style().form_routes[0].rungs[0].min_entries == 1


def test_copy_does_not_leak_between_styles() -> None:
    """A test that breaks one rung cannot change the style another test loads."""
    document = style_document()
    document["form_routes"][0]["rungs"][0]["max_entries"] = 99
    assert load_style().form_routes[0].rungs[0].max_entries != 99
