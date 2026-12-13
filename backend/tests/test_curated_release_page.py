"""Falsifiers for the Watching release page lane (engine 03339786).

Real data: the AniList capture, the watch-28 grab and the saved scenario. Each test
names the consumer-visible failure it catches, not the helper it exercises.
"""

from __future__ import annotations

from copy import deepcopy
from datetime import UTC, datetime

from app.curated.contracts.body_cut import HOUSE_RULE
from app.curated.contracts.common import Reason
from app.curated.contracts.facts import BatchRange, Entry
from app.curated.contracts.form_grammar import FormDirection
from app.curated.contracts.form_route import RouteSelection
from app.curated.editor.desks import desk_for
from app.curated.facts.adapters import anilist
from app.curated.facts.types import StoredVersion
from app.curated.flow.form_primitives import _groups, _kicker, _meta
from app.curated.styles import load_style
from tests.curated_editor_fixtures import facts
from tests.curated_form_fixtures import DIRECTION

STYLE = load_style()


def test_a_stated_source_desk_outranks_the_anilist_shape_claim() -> None:
    """ADR-0134: a claim sits "below the reader's own source move and above a bare kind".

    The same AniList ranking card is a watching item by its shape when no source entry
    speaks (test_curated_release_facts pins that half); once the reader's source move
    states news, the stated desk wins and says so.
    """
    item = facts(kind="article", source="src-AniList dhawk", series="Fool Night")
    item = item.model_copy(
        update={"source_name": "AniList", "shape": "ranking", "outlet": "AniList dhawk"}
    )
    desk, reason = desk_for(item, {"src-AniList dhawk": "news"}, HOUSE_RULE, STYLE)
    assert desk == "news"
    assert reason.code == "desk.stated"
    assert reason.params["desk"] == "news"
    assert desk_for(item, {}, HOUSE_RULE, STYLE)[0] == "watching"


def test_a_generic_source_keeps_its_stated_news_desk() -> None:
    item = facts(kind="article", source="src-bbc", series="A film", series_id="bbc:1")
    item = item.model_copy(update={"source_name": "BBC", "shape": "ranking"})
    assert desk_for(item, {"src-bbc": "news"}, HOUSE_RULE, STYLE)[0] == "news"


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
        "batch_1_px": 167,
        "batch_1_phone": 82,
        "batch_3_px": 160,
        "batch_6_px": 228,
        "batch_12_px": 228,
    }
    assert floors["credit_room_px"] >= floors["credit_foot_gap_px"]
    assert plane.night_fallback == "#101a36"


def test_the_numeral_and_its_art_come_from_the_same_band() -> None:
    from tests.test_curated_anime_look import _compose

    plans = _compose()
    # A desk draws its own sheet and the paper keeps the cover (G17), so the sheet is the first
    # page a franchise band stands on, not the first page of the frame.
    sheet = next(
        page
        for page in plans.page_plans["a4"].pages
        if any((one.group_id or "").startswith("franchise:") for one in page.primitives)
    )
    primitives = list(sheet.primitives)
    numeral = next(primitive for primitive in primitives if primitive.role == "numeral")
    # The page shape marks the lead's title with its franchise; the numeral must name the
    # same one, and borrow that show's own art — never a neighbour's.
    marks = [
        primitive
        for primitive in primitives
        if primitive.role == "title" and primitive.franchise_id
    ]
    assert marks, "the page printed no franchise mark to bind the numeral to"
    band = marks[0]
    assert numeral.group_id is not None
    group = numeral.group_id.removeprefix("franchise:").removesuffix(":numeral")
    assert group == band.franchise_id, (group, band.franchise_id)
    text = " ".join(line.text for line in numeral.lines or ())
    assert text == "09", (text, numeral.group_id, band.franchise_id)
    assert numeral.src in {"asset://anilist/195516-cover.jpg", "asset://anilist/195516-banner.jpg"}
    assert numeral.form is not None and numeral.form.fill_reason is not None
    # Unmeasured art may not be filled (L2.2): the numeral states the refused ratio.
    assert numeral.form.fill_reason.code == "numeral.contrast_low"
    assert numeral.form.fill_src is None
    followers = [primitive for primitive in primitives if primitive.slot == "follower"]
    assert followers, "the page printed no follower band"
    # The marquee's numeral crosses the hero's foot and never reaches the first band.
    assert numeral.y_px < min(primitive.y_px for primitive in followers)


def test_the_watching_title_prints_on_the_dark_plane() -> None:
    """A page-level Look must not make the accessibility check drop every word."""
    from tests.test_curated_anime_look import _compose

    plans = _compose()
    for frame in plans.page_plans:
        # The desk's own sheet, found by the franchise band it prints (G17: the cover comes first).
        sheet = next(
            page
            for page in plans.page_plans[frame].pages
            if any((one.group_id or "").startswith("franchise:") for one in page.primitives)
        )
        titles = [one for one in sheet.primitives if one.role == "title" and one.slot == "lead"]
        assert titles, f"{frame}: no printed lead title"
        assert any("Apothecary" in line.text for one in titles for line in one.lines or ())
