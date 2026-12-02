"""Port falsifiers: cover inheritance, the dark-plane continuation and numeral art.

Split from the release-page fact tests so each file stays inside its size budget.
Real data: the AniList grab, the pinned corpus days and the designed v2 states.
"""

from __future__ import annotations

from datetime import UTC, date, datetime

import pytest

from app.curated.contracts.body_cut import HOUSE_RULE
from app.curated.contracts.facts import BatchRange, Entry, Length
from app.curated.contracts.form_route import RouteSelection
from app.curated.editor.desks import desk_for
from app.curated.facts.adapters import anilist
from app.curated.facts.types import StoredVersion
from app.curated.flow.composition_facts import entries_for, has_aired
from app.curated.flow.form_primitives import _desk, _meta
from app.curated.styles import load_style
from tests.curated_editor_fixtures import edit, edition, facts

STYLE = load_style()


def test_the_rest_of_the_watching_desk_continues_on_the_dark_plane() -> None:
    from app.curated.contracts.page_plan import Page
    from app.curated.flow.continuation import with_continuation
    from tests.test_curated_anime_look import _compose

    videos = [
        facts(
            "v1", kind="video", title="NASA launch", minutes=29, source="src1", creator="NASA"
        ).model_copy(update={"length": Length(value=29, unit="watch", source="stated")}),
        facts(
            "v2",
            kind="video",
            title="Vox explainer",
            minutes=12,
            source="src1",
            creator="Vox",
            published=datetime(2026, 11, 29, 12, tzinfo=UTC),
        ).model_copy(update={"length": Length(value=12, unit="watch", source="stated")}),
    ]
    editorial = edit(edition(*videos, source_desks={"src1": "watching"}))
    base = _compose().page_plans["a4"]
    plan = base.model_copy(
        update={
            "pages": [
                Page(
                    n=1,
                    role="body",
                    section="watch_grid",
                    stock=False,
                    slack_px=0,
                    primitives=[],
                )
            ]
        }
    )
    frame = next(one for one in STYLE.frames if one.frame_id == "a4")
    drawn = with_continuation(
        plan, editorial, {item.item_id: item for item in videos}, STYLE, frame
    )
    page = drawn.pages[0]
    lines = [line.text for part in page.primitives for line in part.lines or ()]
    assert page.stock is True and page.palette is not None
    assert "NASA launch" in lines and "Vox explainer" in lines
    assert "NASA" in lines and "29 min" in lines
    assert "01" in lines and "02" in lines


def test_the_count_line_counts_typed_batches_and_uses_words() -> None:
    def band(number: int, count: int) -> Entry:
        return Entry(
            entry_id=f"anilist:{number}",
            series=f"Show {number}",
            series_id=f"anilist:{number}",
            episode=number,
            batch=BatchRange(
                first=number - count + 1,
                last=number,
                count=count,
                item_ids=tuple(str(index) for index in range(count)),
            ),
        )

    route = _band_route().model_copy(update={"desk_label": "watch.desk"})
    assert _desk([band(9, 3), band(8, 3)], 2, route=route, style=STYLE) == (
        "Watching · Anime · 2 shows · 6 episodes"
    )
    assert _desk([band(9, 1)], 1, route=route, style=STYLE) == (
        "Watching · Anime · 1 show · 1 episode"
    )


def test_the_phone_title_sits_below_the_cover_not_on_it() -> None:
    from tests.test_curated_anime_look import _compose

    plans = _compose()
    primitives = plans.page_plans["phone"].pages[0].primitives
    hero = next(one for one in primitives if one.type == "picture" and one.role == "ground")
    titles = [one for one in primitives if one.role == "title" and one.slot == "lead"]
    band = next(one for one in primitives if one.slot == "follower" and one.type == "picture")
    assert titles, "the hero prints no title"
    # The marquee hero has no cover plate: its title stands at the sky's foot, inside the
    # art, and never spills into the first band below it.
    assert min(one.y_px for one in titles) >= hero.y_px + hero.h_px // 2
    assert max(one.y_px + one.h_px for one in titles) <= band.y_px


def test_the_watching_look_is_a_dark_page_palette() -> None:
    from app.curated.flow.plan import palette_for_look

    look = STYLE.look("watch")
    assert look is not None
    page_palette = palette_for_look(STYLE, look)
    assert page_palette.stock == "#1b211c"
    assert page_palette.chalk == "#f2eee4"


def test_the_watching_desk_row_is_style_data() -> None:
    import json
    from pathlib import Path

    desks = json.loads(
        (Path(__file__).resolve().parents[1] / "app/curated/styles/magazine/desks.json").read_text()
    )
    assert desks["desk_rules"] == [
        {"source_name": "AniList", "shape": "ranking", "desk": "watching", "code": "desk.shape"},
        {"source_name": "AniList", "shape": "story", "desk": "watching", "code": "desk.shape"},
    ]


def test_an_aired_story_card_goes_to_watching_too() -> None:
    item = facts(kind="article", source="src-AniList", series="Aoashi Season 2")
    item = item.model_copy(update={"source_name": "AniList", "shape": "story"})
    style = load_style()
    assert desk_for(item, {"src-AniList": "news"}, HOUSE_RULE, style)[0] == "watching"


def test_a_next_airing_episode_is_not_aired_before_the_edition_morning() -> None:
    future = Entry(
        entry_id="anilist:195516:10",
        series="The Apothecary Diaries",
        episode=10,
        airs_at=datetime(2026, 12, 4, 14, tzinfo=UTC),
    )
    aired = Entry(
        entry_id="anilist:195516:9",
        series="The Apothecary Diaries",
        episode=9,
        airs_at=datetime(2026, 11, 27, 14, tzinfo=UTC),
    )
    day = date(2026, 11, 28)
    assert not has_aired(future, day)
    assert has_aired(aired, day)


def test_the_release_route_never_hands_a_future_row_to_the_drawer() -> None:
    future = Entry(
        entry_id="anilist:195516:10",
        series="The Apothecary Diaries",
        episode=10,
        airs_at=datetime(2026, 12, 4, 14, tzinfo=UTC),
    )
    item = facts(kind="article", source="src-anilist")
    item = item.model_copy(
        update={"entries": (future,), "shape": "programme", "source_name": "AniList"}
    )
    plan = edit(edition(item, day=date(2026, 11, 28)))
    route = RouteSelection.model_validate(
        {
            "route_id": "anime.grid",
            "desk_id": "watching",
            "shape": "programme",
            "form": "anime.poster",
            "rung": 0,
            "entries": 1,
            "min_entries": 1,
            "max_entries": 4,
            "head_block": "watch-hero",
            "slots": [],
            "band_sort": [],
            "floor_px": {"band": 150},
            "reasons": [
                {"kind": "editor", "code": "route.selected", "params": {}},
                {"kind": "editor", "code": "route.rung", "params": {}},
            ],
        }
    )
    assert entries_for(plan, {item.item_id: item}, route) == []


def test_the_editor_route_counts_only_episodes_already_out() -> None:
    from app.curated.editor.form_direction import printed_items

    future = Entry(
        entry_id="anilist:195516:10",
        series="The Apothecary Diaries",
        episode=10,
        airs_at=datetime(2026, 12, 4, 14, tzinfo=UTC),
    )
    item = facts(
        "ep10",
        kind="episode",
        source="src-anilist",
        series="The Apothecary Diaries",
        series_id="anilist:195516",
        episode=10,
        published=datetime(2026, 11, 28, 5, tzinfo=UTC),
    )
    item = item.model_copy(update={"entries": (future,), "shape": "programme"})
    plan = edit(edition(item, day=date(2026, 11, 28)))
    _, entries = printed_items(plan, {item.item_id: item})
    morning = datetime(2026, 11, 28, 6, 30, tzinfo=UTC)
    assert all(entry.airs_at is None or entry.airs_at <= morning for entry in entries)


def test_the_editor_aired_batch_reaches_the_drawer() -> None:
    """A band the editor grouped from aired episodes must not be lost at the flow seam."""
    item = facts(
        "ep9",
        kind="episode",
        series="Fool Night",
        series_id="anilist:213457",
        episode=9,
        published=datetime(2026, 11, 27, 14, tzinfo=UTC),
    )
    plan = edit(edition(item, day=date(2026, 11, 28)))
    route = RouteSelection.model_validate(
        {
            "route_id": "anime.grid",
            "desk_id": "watching",
            "shape": "programme",
            "form": "anime.poster",
            "rung": 0,
            "entries": 1,
            "min_entries": 1,
            "max_entries": 4,
            "head_block": "watch-hero",
            "slots": [],
            "band_sort": [],
            "floor_px": {"band": 150},
            "franchise_bands": (("anilist:213457", ("anilist:213457",)),),
            "reasons": [
                {"kind": "editor", "code": "route.selected", "params": {}},
                {"kind": "editor", "code": "route.rung", "params": {}},
            ],
        }
    )
    rows = entries_for(plan, {item.item_id: item}, route)
    assert len(rows) == 1
    assert rows[0].series == "Fool Night"
    assert rows[0].episode == 9


def test_eligibility_does_not_refuse_an_aired_anime_lead() -> None:
    from app.curated.editor.eligibility import eligibility_of

    item = facts(kind="episode", series="Fool Night", series_id="anilist:213457", episode=8)
    verdict = eligibility_of(item)
    assert verdict.eligible is True
    assert verdict.reason is None


def _band_route() -> RouteSelection:
    """One aired franchise band, as the route states it."""
    return RouteSelection.model_validate(
        {
            "route_id": "anime.grid",
            "desk_id": "watching",
            "shape": "programme",
            "form": "anime.poster",
            "rung": 0,
            "entries": 1,
            "min_entries": 1,
            "max_entries": 4,
            "head_block": "watch-hero",
            "slots": [],
            "band_sort": [],
            "floor_px": {"band": 150},
            "franchise_bands": (("anilist:195604", ("anilist:195604",)),),
            "reasons": [
                {"kind": "editor", "code": "route.selected", "params": {}},
                {"kind": "editor", "code": "route.rung", "params": {}},
            ],
        }
    )


def test_a_series_cover_reaches_the_band_whose_episode_states_none() -> None:
    """The cover belongs to the show; an episode row without one must not empty the hero."""
    from tests.curated_editor_fixtures import legacy_picture

    series = "Black Clover Season 2"
    cover = legacy_picture(
        url="https://s4.anilist.co/file/anilistcdn/media/anime/cover/large/bx195604-tSZcfKbVqSEG.jpg",
        credit="AniList",
        px_w=460,
        px_h=652,
    )
    banner = legacy_picture(
        url="https://s4.anilist.co/file/anilistcdn/media/anime/banner/195604-lQpCzTziSA17.jpg",
        credit="AniList",
        px_w=1900,
        px_h=400,
    )
    episode = facts(
        "ep8",
        kind="episode",
        title=f"{series}: Episode 8",
        series=series,
        series_id="anilist:195604",
        episode=8,
        published=datetime(2026, 11, 21, 14, tzinfo=UTC),
        picture=False,
    )
    episode = episode.model_copy(
        update={
            "shape": "programme",
            "entries": (
                Entry(
                    entry_id="anilist:195604:8",
                    series=series,
                    series_id="anilist:195604",
                    episode=8,
                    airs_at=datetime(2026, 11, 21, 14, tzinfo=UTC),
                    banner=banner,
                ),
            ),
        }
    )
    card = facts(
        "card",
        source="src-card",
        series=series,
        series_id="anilist:195604",
        published=datetime(2026, 11, 28, 5, tzinfo=UTC),
        picture=False,
    )
    card = card.model_copy(update={"source_name": "AniList", "shape": "ranking", "picture": cover})
    plan = edit(edition(episode, card, day=date(2026, 11, 28)))
    rows = entries_for(plan, {episode.item_id: episode, card.item_id: card}, _band_route())
    band = rows[0]
    assert band.picture is not None and band.picture.url == cover.url
    assert any(
        reason.code == "picture.inherited" and reason.params.get("from") == "series"
        for reason in band.limits
    )


def test_an_anilist_item_uses_the_largest_cover_url_it_states() -> None:
    version = StoredVersion(
        item_id="card",
        version_id="card@1",
        source_id="src-anilist",
        plugin_id="anilist",
        type="article",
        payload={
            "media_id": 195604,
            "title": "Black Clover Season 2",
            "url": "https://anilist.co/anime/195604",
            "shape": "ranking",
            "image": {
                "url": "https://s4.anilist.co/file/anilistcdn/media/anime/cover/medium/bx195604-tSZcfKbVqSEG.jpg"
            },
            "image_extra_large": {
                "url": "https://s4.anilist.co/file/anilistcdn/media/anime/cover/large/bx195604-tSZcfKbVqSEG.jpg"
            },
        },
    )
    picture = anilist.draft(version).picture
    assert picture is not None and picture.url is not None and "/cover/large/" in picture.url


@pytest.mark.asyncio()
async def test_the_ingest_picture_desk_measures_the_extra_large_cover() -> None:
    """The nightly must carry the hero's own pixels through facts_for."""
    from io import BytesIO

    from PIL import Image

    from app.services.picture_sizes import Decoded, record_quality

    url = "https://s4.anilist.co/file/anilistcdn/media/anime/cover/large/bx195604-tSZcfKbVqSEG.jpg"
    output = BytesIO()
    Image.new("RGB", (460, 652), (90, 130, 170)).save(output, format="PNG")

    async def fetch(address: str) -> Decoded:
        assert address == url
        return Decoded(body=output.getvalue())

    updated, filled = await record_quality({"image_extra_large": {"url": url}}, fetch)
    assert filled == 1
    facts_payload = updated["image_extra_large"]["picture_facts"]
    assert facts_payload["capacity"]["px_w"] == 460
    assert facts_payload["capacity"]["px_h"] == 652


def test_the_marquee_hero_bleeds_as_style_data() -> None:
    """r7's hero is one wide sky: the shape's picture states the bleed, not a poster plate."""
    import json
    from pathlib import Path

    blocks = json.loads(
        (
            Path(__file__).resolve().parents[1] / "app/curated/styles/magazine/blocks.json"
        ).read_text()
    )
    shape = blocks["blocks"]["watch.p1"]["primitives"][0]
    sky = next(one for one in shape["children"] if one["id"] == "sky")
    picture = next(one for one in sky["children"][0]["children"] if one.get("type") == "picture")
    assert "bleed" in picture["effects"]
    assert "width" in picture["bleed_to"]


def test_two_aired_episodes_of_one_show_reach_the_drawer_as_one_band() -> None:
    """A repeated franchise must not print twice or pair its numeral with an older band."""
    series = "The Apothecary Diaries Season 3"
    item = facts(
        "ep7-8",
        kind="episode",
        title=series,
        series=series,
        series_id="anilist:195516",
        episode=8,
        published=datetime(2026, 11, 20, 14, tzinfo=UTC),
        picture=False,
    )
    item = item.model_copy(
        update={
            "shape": "programme",
            "entries": (
                Entry(
                    entry_id="anilist:195516:7",
                    series=series,
                    series_id="anilist:195516",
                    episode=7,
                    airs_at=datetime(2026, 11, 13, 14, tzinfo=UTC),
                ),
                Entry(
                    entry_id="anilist:195516:8",
                    series=series,
                    series_id="anilist:195516",
                    episode=8,
                    airs_at=datetime(2026, 11, 20, 14, tzinfo=UTC),
                ),
            ),
        }
    )
    plan = edit(edition(item, day=date(2026, 11, 21)))
    route = _band_route().model_copy(
        update={"franchise_bands": (("anilist:195516", ("anilist:195516:8", "anilist:195516:7")),)}
    )
    rows = entries_for(plan, {item.item_id: item}, route)
    assert len(rows) == 1
    assert rows[0].episode == 8
    assert rows[0].batch is not None and (rows[0].batch.first, rows[0].batch.last) == (7, 8)
    assert _meta([rows[0]], style=STYLE) == "Ep 07\u201308 \u00b7 Fri 20 Nov \u00b7 14:00"


def test_a_show_without_any_cover_prints_band_art_at_its_own_size() -> None:
    """No cover anywhere means honest band art, not an empty half page or a stand-in."""
    from app.curated.editor.plan import make_plan
    from app.services.curated_compose import compose_plans
    from tests.test_curated_anime_look import TITLE, _entries

    rows = tuple(entry.model_copy(update={"picture": None}) for entry in _entries())
    # The rows are AniList episodes, so the item claims as the adapter states it: `episode`,
    # with a series and an episode number (B1a: `video` is the YouTube room).
    item = facts(
        "i1",
        kind="episode",
        title=TITLE,
        minutes=10,
        picture=False,
        series=TITLE,
        series_id="anilist:195516",
        episode=9,
    )
    item = item.model_copy(update={"shape": "programme", "entries": rows, "lead_colour": "#e4a128"})
    editorial = make_plan(
        edition(item, source_desks={"src1": "watching"}),
        cut_rule=HOUSE_RULE,
        style=STYLE,
    )
    plans = compose_plans(style=STYLE, editorial=editorial, facts={"i1": item}, frames=("a4",))
    # The desk draws its own sheet; the paper keeps the cover (G17), so the band art stands on
    # the sheet, not on page 1.
    sheet = next(
        page
        for page in plans.page_plans["a4"].pages
        if any((one.group_id or "").startswith("franchise:") for one in page.primitives)
    )
    primitives = sheet.primitives
    hero = [
        primitive
        for primitive in primitives
        if primitive.type == "picture"
        and primitive.role in ("picture", "ground")
        and primitive.slot in ("lead", None)
    ]
    assert hero, "the page printed no hero art"
    assert hero[0].src is not None and "banner" in hero[0].src
    native = hero[0].picture_scale.native_px if hero[0].picture_scale else None
    assert native is not None and hero[0].w_px <= native[0]


def _diptych_halves(primitives: list[dict]) -> list[dict]:
    """The diptych's two plate stacks: the row whose halves each hang a layer on their art.

    Found by shape, not by path: the block moved its rows under one `group` region (CV1b)
    and a path-pinned test failed only on the move (`StopIteration`, a stale `figure`).
    """
    for node in _every(primitives):
        if node.get("type") != "row":
            continue
        halves = node.get("children") or []
        if len(halves) != 2:
            continue
        if all(
            any(child.get("type") == "layer" for child in _every(one.get("children") or []))
            for one in halves
        ):
            return halves
    raise AssertionError("the diptych states no row of two plate stacks")


def _every(nodes: list[dict]) -> list[dict]:
    out: list[dict] = []
    for node in nodes:
        out.append(node)
        out.extend(_every(node.get("children") or []))
    return out


def test_the_two_show_rung_names_a_diptych_block() -> None:
    """Aired show count selects the block; Python does not branch on the number.

    The two-show rung is `watch.diptych` and states what did not separate its halves
    (`equal_fact: entry.episode`) — the hero was withdrawn (`f06d3500`), not renamed, and
    ADR-0114's candidate chooser ("built after page-shapes B1b-3 lands, as AF1") has not
    replaced the single `composition` row yet.
    """
    import json
    from pathlib import Path

    root = Path(__file__).resolve().parents[1] / "app/curated/styles/magazine"
    forms = json.loads((root / "forms.json").read_text())
    route = next(one for one in forms["form_routes"] if one["route_id"] == "anime.grid")
    two = next(one for one in route["rungs"] if one["min_entries"] == 2)
    assert two["composition"] == "watch.diptych"
    assert two["equal_fact"] == "entry.episode"
    assert two.get("followers") is False
    blocks = json.loads((root / "blocks.json").read_text())
    # L2.3: the diptych is a page shape — one `regions` block whose plate row holds the
    # two halves, one layer per show with its own entry.
    shape = blocks["blocks"]["watch.diptych"]["primitives"][0]
    assert shape["type"] == "regions"
    halves = _diptych_halves(shape["children"])
    assert [one.get("entry") for one in halves] == [None, 1]
    assert all(
        any(
            child.get("type") == "layer" and child.get("source") == "entry.picture"
            for child in _every(one.get("children") or [])
        )
        for one in halves
    ), "a half hangs no layer on its own show's art"


def test_a_bad_rung_block_name_fails_as_a_typed_style_error() -> None:
    import pytest
    from pydantic import ValidationError

    from app.curated.contracts.style import Style
    from app.curated.styles import style_document

    document = style_document()
    route = next(one for one in document["form_routes"] if one["route_id"] == "anime.grid")
    route["rungs"][1]["composition"] = "watch.missing_block"
    with pytest.raises(ValidationError, match=r"blocks\.json"):
        Style.model_validate(document)


def test_recompose_by_count_is_a_forms_row_not_a_python_branch() -> None:
    import json
    from pathlib import Path

    root = Path(__file__).resolve().parents[1] / "app/curated/styles/magazine"
    forms = json.loads((root / "forms.json").read_text())
    route = next(one for one in forms["form_routes"] if one["route_id"] == "anime.grid")
    assert route["count_from"] == "franchises"
    assert [
        (rung["min_entries"], rung["max_entries"], rung["composition"])
        for rung in route["rungs"][:3]
    ] == [
        (1, 1, "watch.p1"),
        (2, 2, "watch.diptych"),
        (3, 5, "watch.p1"),
    ]
    # The diptych's geometry is its `blocks.json` primitives and `tokens.json` type rows;
    # the plane's `diptych_*` floors drew the retired drawer and are gone (ruling 3).
    tokens = json.loads((root / "tokens.json").read_text())
    floors = tokens["form"]["plane.watch"]["floor_px"]
    assert not [name for name in floors if name.startswith("diptych_")]
