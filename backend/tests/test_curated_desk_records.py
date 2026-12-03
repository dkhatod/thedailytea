"""Desk records are style data, and a bad row is refused by name."""

from __future__ import annotations

import pytest
from pydantic import ValidationError

from app.curated.contracts.body_cut import HOUSE_RULE
from app.curated.editor.desks import desk_for
from app.curated.styles import load_style, style_document
from tests.test_curated_editor import facts


def _bad_style(**changes: object) -> object:
    from app.curated.contracts.style import Style

    document = style_document()
    # A position the shipped style does not hold, so a section added to the preset can never
    # collide with this fixture and mask the rule the test is about.
    free_position = max(int(row["position"]) for row in document["desks"]) + 1
    document["desks"].append(
        {
            "id": "s9",
            "name": "A new section",
            "format": "poster",
            "position": free_position,
            "claim": [{"path": "facts.kind", "op": "eq", "value": "article"}],
            "hidden": False,
        }
    )
    document["desks"][-1].update(changes)
    return Style.model_validate(document)


def test_each_watching_room_claims_its_own_kind_from_its_style_record() -> None:
    """Two rooms, two rows: the Anime desk claims an aired episode, YouTube a video.

    Both are subsections of one Watching section (`parent`), and neither needs an engine
    line to be claimed: the rows state the fact and the priority decides who is first.
    """
    style = load_style()
    anime = next(one for one in style.desks if one.id == "watching")
    youtube = next(one for one in style.desks if one.id == "youtube")
    assert anime.format == "watch_grid" and anime.parent is None
    assert youtube.format == "watch_channels" and youtube.parent == "watching"
    episode = facts(kind="episode", minutes=25, series="A show", series_id="anilist:1", episode=7)
    desk, reason = desk_for(episode, {}, HOUSE_RULE, style)
    assert desk == "watching"
    assert reason.code == "desk.kind"
    video = facts(kind="video", minutes=5)
    desk, reason = desk_for(video, {}, HOUSE_RULE, style)
    assert desk == "youtube"
    assert reason.code == "desk.kind"


def test_unknown_format_names_file_key_allowed_set_and_fix() -> None:
    with pytest.raises(ValidationError) as raised:
        _bad_style()
    message = str(raised.value)
    assert "desks.json" in message
    assert "s9" in message
    assert "poster" in message
    assert "briefing" in message and "digest" in message
    assert "Fix:" in message


def test_unknown_fact_path_and_duplicate_id_are_refused() -> None:
    with pytest.raises(ValidationError, match=r"facts\.no_such_fact"):
        _bad_style(
            format="digest",
            claim=[{"path": "facts.no_such_fact", "op": "eq", "value": "x"}],
        )
    with pytest.raises(ValidationError, match="used twice"):
        _bad_style(id="news", format="digest")


def test_no_section_row_names_a_source() -> None:
    """The style claims by typed facts only (ADR-0134 §1.12): a name routes nothing any more.

    A source's behaviour lives in its own facts adapter, and a reader's own move outranks every
    row. Both tables that named a source are gone, so this test is the rule that keeps them gone.
    """
    document = style_document()
    assert "desk_rules" not in document
    for row in document["desks"]:
        assert "subject_claim" not in row, f"{row['id']} still claims by an outlet"
        for predicate in row["claim"]:
            assert predicate["path"].startswith("facts."), predicate
            assert not any(
                name in str(predicate.get("value", ""))
                for name in ("AniList", "web_recipe", "google_news", "youtube", "spotify")
            ), f"{row['id']} names a plugin or a source in a claim"
