"""Falsifiers for the Watching release page lane (engine 03339786).

Real data: the AniList capture, the watch-28 grab and the saved scenario. Each test
names the consumer-visible failure it catches, not the helper it exercises.
"""

from __future__ import annotations

from copy import deepcopy
from datetime import UTC, date, datetime

import pytest

from app.curated.contracts.body_cut import HOUSE_RULE
from app.curated.contracts.common import Reason
from app.curated.contracts.facts import BatchRange, Entry
from app.curated.contracts.form_grammar import FormDirection
from app.curated.contracts.form_route import RouteSelection
from app.curated.editor.desks import desk_for
from app.curated.facts.adapters import anilist
from app.curated.facts.types import StoredVersion
from app.curated.flow.composition_facts import entries_for, has_aired
from app.curated.flow.form_primitives import _groups, _kicker, _meta
from app.curated.styles import load_style
from tests.curated_editor_fixtures import edit, edition, facts
from tests.curated_form_fixtures import DIRECTION

STYLE = load_style()


def test_an_anilist_show_card_is_a_watching_item_even_when_source_says_news() -> None:
    item = facts(kind="article", source="src-AniList dhawk", series="Fool Night")
    item = item.model_copy(
        update={"source_name": "AniList", "shape": "ranking", "outlet": "AniList dhawk"}
    )
    desk, reason = desk_for(item, {"src-AniList dhawk": "news"}, HOUSE_RULE)
    assert desk == "watching"
    assert reason.code == "desk.shape"
    assert reason.params["desk"] == "watching"


def test_a_generic_source_keeps_its_stated_news_desk() -> None:
    item = facts(kind="article", source="src-bbc", series="A film", series_id="bbc:1")
    item = item.model_copy(update={"source_name": "BBC", "shape": "ranking"})
    assert desk_for(item, {"src-bbc": "news"}, HOUSE_RULE)[0] == "news"


def test_the_typed_batch_prints_the_range_and_its_own_air_time() -> None:
    batch = BatchRange(
        first=7,
        last=9,
        count=3,
        aired_from=datetime(2026, 11, 25, 14, tzinfo=UTC),
        aired_to=datetime(2026, 11, 27, 14, tzinfo=UTC),
        item_ids=("a", "b", "c"),
    )
    entry = Entry(
        entry_id="anilist:195516:9", series="The Apothecary Diaries", episode=9, batch=batch
    )
    assert _meta([entry], style=STYLE) == "Ep 07\u201309 \u00b7 Fri 27 Nov \u00b7 14:00"


def test_a_single_episode_keeps_the_style_word_without_python_range_formatting() -> None:
    entry = Entry(entry_id="anilist:195516:9", series="The Apothecary Diaries", episode=9)
    assert _meta([entry], style=STYLE) == "Ep 09"


def test_a_one_episode_batch_does_not_claim_a_range() -> None:
    batch = BatchRange(
        first=9,
        last=9,
        count=1,
        item_ids=("anilist:195516",),
        limits=(
            Reason(kind="editor", code="batch.from_next_airing", params={"next": 10, "episode": 9}),
        ),
    )
    entry = Entry(
        entry_id="anilist:195516", series="The Apothecary Diaries", episode=9, batch=batch
    )
    assert _meta([entry], style=STYLE) == "Ep 09"


def test_six_weekly_episodes_do_not_force_the_binge_label() -> None:
    direction = FormDirection.model_validate(
        {
            **deepcopy(DIRECTION),
            "kicker": {
                "code": "new",
                "vocabulary": ["binge_drop", "new"],
                "predicate": {"path": "entries", "op": "present"},
            },
        }
    )
    rows = [Entry(entry_id=f"e{episode}", episode=episode) for episode in range(1, 7)]
    assert _kicker(direction, STYLE, rows) != "Binge drop"


def test_an_aired_episode_keeps_its_own_banner_as_band_material() -> None:
    version = StoredVersion(
        item_id="ep9",
        version_id="ep9@1",
        source_id="src-anilist",
        plugin_id="anilist",
        type="article",
        payload={
            "media_id": 195516,
            "title": "The Apothecary Diaries Season 3: Episode 9",
            "url": "https://anilist.co/anime/195516",
            "episode": 9,
            "aired_at": "2026-11-27T14:00:00+00:00",
            "image": {"url": "https://example.test/cover.jpg", "width": 460, "height": 652},
            "banner_image": {
                "url": "https://example.test/banner.jpg",
                "width": 1900,
                "height": 400,
            },
        },
    )
    entries = anilist.draft(version).entries
    assert any(entry.episode == 9 and entry.banner is not None for entry in entries)


def test_next_airing_episode_states_only_the_latest_episode_already_out() -> None:
    version = StoredVersion(
        item_id="card-1",
        version_id="card-1@1",
        source_id="src-anilist",
        plugin_id="anilist",
        type="article",
        payload={
            "media_id": 195516,
            "title": "The Apothecary Diaries Season 3",
            "url": "https://anilist.co/anime/195516",
            "shape": "ranking",
            "nextAiringEpisode": {"episode": 8, "airingAt": 1796392800},
        },
    )
    entries = anilist.draft(version).entries
    assert len(entries) == 1
    entry = entries[0]
    assert entry.episode == 7
    assert entry.batch is not None and entry.batch.count == 1
    assert any(reason.code == "batch.from_next_airing" for reason in entry.batch.limits)


def test_one_show_owns_one_band_on_a_page() -> None:
    selection = RouteSelection.model_validate(
        {
            "route_id": "anime.grid",
            "desk_id": "watching",
            "shape": "programme",
            "form": "anime.poster",
            "rung": 0,
            "entries": 2,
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
    rows = [
        Entry(entry_id="a:1", series="Fool Night", series_id="anilist:213457", episode=1),
        Entry(entry_id="a:2", series="Fool Night", series_id="anilist:213457", episode=2),
    ]
    assert len(_groups(selection, rows)) == 1


def test_the_watching_plane_owns_its_own_bleed_and_geometry() -> None:
    plane = STYLE.tokens.form.root["plane.watch"]
    floors = plane.floor_px
    assert floors["poster_x"] == 0
    assert {key: value for key, value in floors.items() if key.startswith("batch_")} == {
        "batch_1_px": 80,
        "batch_3_px": 160,
        "batch_6_px": 228,
        "batch_12_px": 228,
    }
    assert floors["credit_room_px"] >= floors["credit_foot_gap_px"]
    assert plane.night_fallback == "#101a36"


def test_the_numeral_and_its_art_come_from_the_same_band() -> None:
    from tests.test_curated_anime_look import _compose

    plans = _compose()
    primitives = [
        primitive for page in plans.page_plans["a4"].pages[:1] for primitive in page.primitives
    ]
    numeral = next(primitive for primitive in primitives if primitive.role == "numeral")
    bands = [
        primitive
        for primitive in primitives
        if str(primitive.group_id or "").startswith("franchise:")
        and any("Ep " in line.text for line in primitive.lines or ())
    ]
    assert bands, "the page printed no band range to bind the numeral to"
    band = bands[0]
    assert numeral.group_id.split(":")[1] == band.group_id.split(":")[1]
    text = " ".join(line.text for line in numeral.lines or ())
    assert text == "09", (text, numeral.group_id, band.group_id)
    assert numeral.src is not None and numeral.src.endswith("195516-banner.jpg")
    followers = [
        primitive
        for primitive in primitives
        if primitive.type == "picture" and str(primitive.group_id or "").endswith(":field")
    ]
    assert followers
    assert numeral.y_px + numeral.h_px <= min(primitive.y_px for primitive in followers)


def test_the_watching_title_prints_on_the_dark_plane() -> None:
    """A page-level Look must not make the accessibility check drop every word."""
    from tests.test_curated_anime_look import _compose

    plans = _compose()
    for frame in plans.page_plans:
        primitives = plans.page_plans[frame].pages[0].primitives
        titles = [one for one in primitives if one.role == "title" and one.slot == "lead"]
        assert titles, f"{frame}: no printed lead title"
        assert any("Apothecary" in line.text for one in titles for line in one.lines or ())


def test_the_phone_title_sits_below_the_cover_not_on_it() -> None:
    from tests.test_curated_anime_look import _compose

    plans = _compose()
    primitives = plans.page_plans["phone"].pages[0].primitives
    hero = next(one for one in primitives if one.type == "picture" and one.role == "picture")
    numeral = next(one for one in primitives if one.role == "numeral" and one.slot == "lead")
    titles = [one for one in primitives if one.role == "title" and one.slot == "lead"]
    band = next(one for one in primitives if one.slot == "follower" and one.type == "picture")
    assert titles
    assert min(one.y_px for one in titles) >= hero.y_px + hero.h_px
    assert min(one.y_px for one in titles) >= numeral.y_px + numeral.h_px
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
    assert desk_for(item, {"src-AniList": "news"}, HOUSE_RULE)[0] == "watching"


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
    assert picture is not None and "/cover/large/" in picture.url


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


def test_the_poster_layer_bleeds_as_style_data() -> None:
    import json
    from pathlib import Path

    blocks = json.loads(
        (
            Path(__file__).resolve().parents[1] / "app/curated/styles/magazine/blocks.json"
        ).read_text()
    )
    plate = next(
        primitive
        for primitive in blocks["blocks"]["watch.p1"]["primitives"][0]["children"]
        if primitive.get("style") == "poster.plate"
    )
    assert "bleed" in plate["effects"]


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
    item = facts("i1", kind="video", title=TITLE, minutes=10, picture=False)
    item = item.model_copy(update={"shape": "programme", "entries": rows, "lead_colour": "#e4a128"})
    editorial = make_plan(
        edition(item, source_desks={"src1": "watching"}),
        cut_rule=HOUSE_RULE,
        style=STYLE,
    )
    plans = compose_plans(style=STYLE, editorial=editorial, facts={"i1": item}, frames=("a4",))
    primitives = plans.page_plans["a4"].pages[0].primitives
    hero = [
        primitive
        for primitive in primitives
        if primitive.type == "picture" and primitive.role == "picture" and primitive.slot == "lead"
    ]
    assert hero, "the page printed no hero art"
    assert hero[0].src is not None and "banner" in hero[0].src
    native = hero[0].picture_scale.native_px if hero[0].picture_scale else None
    assert native is not None and hero[0].w_px <= native[0]
