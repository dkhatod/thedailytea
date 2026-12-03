"""Falsifiers for the release-page FACTS commit (engine 03339786).

Real data: the AniList capture, the watch-28 grab and the saved scenario. Each test
names the consumer-visible failure it catches, not the helper it exercises.
"""

from __future__ import annotations

from copy import deepcopy
from datetime import UTC, date, datetime

from app.curated.contracts.body_cut import HOUSE_RULE
from app.curated.contracts.common import Reason
from app.curated.contracts.facts import BatchRange, Entry
from app.curated.contracts.form_grammar import FormDirection
from app.curated.contracts.form_route import RouteSelection
from app.curated.editor.desks import desk_for
from app.curated.facts.adapters import anilist
from app.curated.facts.types import StoredVersion
from app.curated.flow.composition_facts import entries_for, has_aired
from app.curated.flow.form_primitives import _kicker, _meta
from app.curated.styles import load_style
from tests.curated_editor_fixtures import edit, edition, facts
from tests.curated_form_fixtures import DIRECTION

STYLE = load_style()


def test_an_anilist_ranking_card_is_a_watching_item_by_the_shape_it_states() -> None:
    """Its ranking claim is more specific than any desk's kind claim, so no source entry is needed.

    The style used to name this source in a `desk_rules` row; the row is gone and the same card
    is claimed by the fact it states (ADR-0134 §1.12).
    """
    item = facts(kind="article", source="src-AniList dhawk", series="Fool Night")
    item = item.model_copy(
        update={"source_name": "AniList", "shape": "ranking", "outlet": "AniList dhawk"}
    )
    desk, reason = desk_for(item, {}, HOUSE_RULE, load_style())
    assert desk == "watching"
    assert reason.code == "desk.shape"
    assert reason.params["desk"] == "watching"


def test_a_generic_source_keeps_its_stated_news_desk() -> None:
    item = facts(kind="article", source="src-bbc", series="A film", series_id="bbc:1")
    item = item.model_copy(update={"source_name": "BBC", "shape": "ranking"})
    assert desk_for(item, {"src-bbc": "news"}, HOUSE_RULE, load_style())[0] == "news"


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


def test_the_watching_desk_row_is_style_data() -> None:
    import json
    from pathlib import Path

    desks = json.loads(
        (Path(__file__).resolve().parents[1] / "app/curated/styles/magazine/desks.json").read_text()
    )
    # A section claims by typed facts and never by a source's name (ADR-0134 §1.12).
    assert "desk_rules" not in desks
    watching = next(row for row in desks["desks"] if row["id"] == "watching")
    assert {"path": "facts.shape", "op": "eq", "value": "ranking"} in watching["claim"]
    assert all(
        predicate["path"].startswith("facts.")
        for row in desks["desks"]
        for predicate in row["claim"]
    )


def test_a_reader_s_stated_desk_beats_every_claim() -> None:
    """The reader's own move wins. A style row that named the source used to beat it, and that
    is the drift this retirement removed (ADR-0134 §1.12): a fact claims, a name does not."""
    item = facts(kind="article", source="src-AniList", series="Aoashi Season 2")
    item = item.model_copy(update={"source_name": "AniList", "shape": "story"})
    assert desk_for(item, {"src-AniList": "news"}, HOUSE_RULE, load_style())[0] == "news"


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


def test_eligibility_does_not_refuse_an_aired_anime_lead() -> None:
    from app.curated.editor.eligibility import eligibility_of

    item = facts(kind="episode", series="Fool Night", series_id="anilist:213457", episode=8)
    verdict = eligibility_of(item)
    assert verdict.eligible is True
    assert verdict.reason is None
