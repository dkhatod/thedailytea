"""FormRoute lane 2: typed next entries from stated facts, and typed form ids.

The real rows come from the saved 28 Nov 2026 watching capture. Every hand-made
payload changes one fact from those rows, so a red test names a missing rule
rather than a collection error.
"""

from __future__ import annotations

import json
from datetime import UTC, datetime
from pathlib import Path

import pytest
from pydantic import ValidationError

from app.curated.contracts.facts import ItemFacts
from app.curated.contracts.style import Style
from app.curated.contracts.tokens import TokenSheet
from app.curated.facts import StoredVersion, build_facts
from app.curated.probes.review import CORPUS as _REAL_CORPUS
from app.curated.styles import load_style, style_document

ROOT = Path(__file__).resolve().parents[2]

_CORPUS = _REAL_CORPUS / "watching-2026-11-28.json"
REAL_CORPUS = (
    _CORPUS
    if _CORPUS.exists()
    else (ROOT.parent.parent / "thedailytea/harness-local/corpus/real/watching-2026-11-28.json")
)

requires_corpus = pytest.mark.skipif(
    not REAL_CORPUS.exists(),
    reason="the private corpus is absent; harness-local/ is untracked",
)


def _version(payload: dict[str, object], **overrides: object) -> StoredVersion:
    data: dict[str, object] = {
        "item_id": "i1",
        "version_id": "v1",
        "source_id": "AniList itsac3d",
        "plugin_id": "anilist",
        "type": "article",
        "title": "Coming up on your list",
        "url": "https://anilist.co/user/itsac3d/animelist?coming=2026-11-28",
        "published_at": datetime(2026, 11, 28, 14, 0, tzinfo=UTC),
        "payload": payload,
        "outlet": "AniList",
    }
    data.update(overrides)
    return StoredVersion(**data)  # type: ignore[arg-type]


def _real_listing() -> StoredVersion:
    saved = json.loads(REAL_CORPUS.read_text())
    item = next(row for row in saved["items"] if row["payload"].get("next"))
    return _version(
        item["payload"],
        item_id=item["item_id"],
        version_id=item["version_id"],
        title=item["title"],
        url=item["url"],
        published_at=datetime.fromisoformat(item["published_at"]),
    )


def _next_row(**changes: object) -> dict[str, object]:
    row: dict[str, object] = {
        "media_id": 195516,
        "series": "The Apothecary Diaries Season 3",
        "episode": 10,
        "of": 12,
        "airs_at": "2026-12-04T14:00:00+00:00",
        "image": {"url": "https://example.test/cover.jpg", "credit": "AniList"},
    }
    row.update(changes)
    return row


def test_typoed_form_token_id_is_refused_at_style_load() -> None:
    """A route that names a token id the sheet does not hold is not a loadable style."""
    document = style_document()
    document["form_routes"][0]["grammar"]["plane"] = "plane.watchh"
    with pytest.raises(ValidationError) as caught:
        Style.model_validate(document)
    assert "plane.watchh" in str(caught.value)


def test_typoed_form_token_key_is_refused_at_style_load() -> None:
    """The other side of the same boundary: a key the route names must exist."""
    document = style_document()
    form = document["tokens"]["form"].root
    form["plane.watchh"] = form.pop("plane.watch")
    with pytest.raises(ValidationError) as caught:
        Style.model_validate(document)
    assert "plane.watch" in str(caught.value)


def test_a_malformed_form_token_value_is_refused_at_load() -> None:
    """The form map holds typed values, not `object`: a string order is a bad sheet."""
    document = json.loads((ROOT / "backend/app/curated/styles/magazine/tokens.json").read_text())
    document["form"]["plane.watch"]["order"] = "atmosphere"
    with pytest.raises(ValidationError):
        TokenSheet.model_validate(document)


@requires_corpus
def test_real_next_rows_become_two_typed_entries_with_stable_ids() -> None:
    """The saved listing's two rows are facts, each named by its media and episode."""
    facts = build_facts(_real_listing())
    entries = facts.entries
    assert [(entry.entry_id, entry.episode) for entry in entries] == [
        ("anilist:195516:10", 10),
        ("anilist:195604:10", 10),
    ]
    first = entries[0]
    assert first.series == "The Apothecary Diaries Season 3"
    assert first.series_id == "anilist:195516"
    assert first.of == 12
    assert first.airs_at == datetime(2026, 12, 4, 14, 0, tzinfo=UTC)
    assert first.studio == "OLM"
    assert first.colour == "#e4a128"
    assert first.picture is not None and first.picture.url is not None
    assert first.picture.url.startswith("https://s4.anilist.co/")
    assert first.banner is not None and first.banner.url is not None
    assert first.banner.url.startswith("https://s4.anilist.co/")
    assert not any("zone" in name or "time" in name for name in type(first).model_fields)


def test_new_anilist_fields_are_typed_and_absence_stays_absent() -> None:
    """The new payload keys travel as records; a row without them states none of them."""
    payload: dict[str, object] = {
        "title": "Coming up on your list",
        "next": [
            _next_row(
                banner="https://example.test/banner.jpg",
                cover_color="#E4A128",
                titles={"english": "Apothecary", "romaji": "Kusuriya", "native": "薬屋"},
                relations=[{"relation_type": "PARENT", "media_id": 195515, "title": "Earlier"}],
                studios=[{"id": 1, "name": "OLM", "isAnimationStudio": True}],
            ),
            _next_row(media_id=195604, episode=11, of=None, image=None),
        ],
    }
    first, second = build_facts(_version(payload)).entries
    assert first.colour == "#e4a128"
    assert first.banner is not None and first.banner.url == "https://example.test/banner.jpg"
    assert (first.titles.english, first.titles.native) == ("Apothecary", "薬屋")
    assert [(relation.media_id, relation.relation_type) for relation in first.relations] == [
        (195515, "PARENT")
    ]
    assert [(studio.studio_id, studio.name, studio.animation) for studio in first.studios] == [
        (1, "OLM", True)
    ]
    assert (second.banner, second.colour, second.picture) == (None, None, None)
    assert (second.titles.english, second.relations, second.studios) == (None, (), ())


def test_a_bad_episode_string_stays_a_row_with_a_limit() -> None:
    """An unreadable number does not delete the row and does not become a guess."""
    payload: dict[str, object] = {
        "title": "Coming up on your list",
        "next": [_next_row(episode="ten")],
    }
    entry = build_facts(_version(payload)).entries[0]
    assert entry.episode is None
    assert entry.entry_id == "anilist:195516:ten"
    assert entry.limits and entry.limits[0].kind == "limit"
    assert entry.limits[0].code == "facts.entry_value_unreadable"
    assert entry.limits[0].params == {"entry_id": "anilist:195516:ten", "field": "episode"}


def test_each_unreadable_entry_value_gets_its_own_limit() -> None:
    """Three bad facts in one row are three limits, not one silent omission."""
    payload: dict[str, object] = {
        "title": "Coming up on your list",
        "next": [
            _next_row(episode="ten", of="twelve", airs_at="not-an-instant"),
        ],
    }
    entry = build_facts(_version(payload)).entries[0]
    assert [reason.params["field"] for reason in entry.limits] == [
        "episode",
        "of",
        "airs_at",
    ]
    assert all(reason.kind == "limit" for reason in entry.limits)


def test_relation_and_studio_facts_are_route_paths() -> None:
    """A route may bind the new typed fields, or it could never use their facts."""
    from app.curated.contracts.form_route import FACT_PATHS

    assert {"entry.relations", "entry.studios"} <= FACT_PATHS


def test_zero_and_one_thousand_entries_are_both_finite() -> None:
    """The ladder's ends: absence is an empty tuple; a crowd keeps unique ids."""
    assert build_facts(_version({"title": "Coming up on your list"})).entries == ()
    rows: list[object] = [
        _next_row(media_id=195516, episode=number, image=None) for number in range(1, 1001)
    ]
    payload: dict[str, object] = {"title": "Coming up on your list", "next": rows}
    entries = build_facts(_version(payload)).entries
    assert len(entries) == 1000
    assert len({entry.entry_id for entry in entries}) == 1000
    assert entries[999].episode == 1000


def test_a_long_title_with_no_art_states_no_picture() -> None:
    """A 120-character title and no artwork are facts, never a fabricated frame."""
    title = ("The harbour ferry keeps its early sailing " * 4)[:120]
    assert len(title) == 120
    facts = build_facts(_version({"title": title}, title=title))
    assert facts.title == title
    assert facts.picture is None
    assert facts.entries == ()


def test_picture_credit_comes_only_from_a_stated_credit() -> None:
    """An alt that names a maker is not a credit the source stated."""
    stated = build_facts(
        _version(
            {
                "title": "A ferry at the quay",
                "image": {
                    "url": "https://example.test/ferry.jpg",
                    "alt": "A ferry at the quay",
                    "credit": "Harbour Board",
                },
            }
        )
    )
    assert stated.picture is not None
    assert stated.picture.credit == "Harbour Board"

    guessed = build_facts(
        _version(
            {
                "title": "A ferry at the quay",
                "image": {
                    "url": "https://example.test/ferry.jpg",
                    "alt": "Cover by Harbour Board",
                },
            }
        )
    )
    assert guessed.picture is not None
    assert guessed.picture.credit is None


def test_house_style_still_loads_with_typed_form_ids() -> None:
    """The positive control: every landed route and every form token load.

    Amendment 19 adds the reading route and its tokens; amendment 21 adds the
    measured palette ground; the procedure board reuses the reading tokens.
    Neither replaces the watch route or its five tokens.
    """
    style = load_style()
    assert {route.route_id for route in style.form_routes} == {
        "anime.grid",
        "news.front",
        "procedure.board",
    }
    assert set(style.tokens.form.root) == {
        "plane.watch",
        "fill.display",
        "scale.two_level",
        "palette.hero",
        "kicker.watch",
        "plane.reading",
        "fill.reading",
        "scale.reading",
        "palette.reading",
        "kicker.reading",
    }
    assert "facts.entry_value_unreadable" in style.reason_text
    assert isinstance(build_facts(_version({"title": "A ferry at the quay"})), ItemFacts)
