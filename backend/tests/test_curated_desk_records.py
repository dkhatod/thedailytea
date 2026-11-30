"""Desk records are style data, and a bad row is refused by name."""

from __future__ import annotations

import json

import pytest
from pydantic import ValidationError

from app.curated.contracts.body_cut import HOUSE_RULE
from app.curated.editor.desks import desk_for
from app.curated.styles import load_style, style_document
from tests.test_curated_editor import facts


def _bad_style(**changes: object) -> object:
    from app.curated.contracts.style import Style

    document = style_document()
    document["desks"].append(
        {
            "id": "s9",
            "name": "A new section",
            "format": "poster",
            "position": 7,
            "claim": [{"path": "facts.kind", "op": "eq", "value": "article"}],
            "hidden": False,
        }
    )
    document["desks"][-1].update(changes)
    return Style.model_validate(document)


def test_watching_claims_a_video_from_its_style_record() -> None:
    style = load_style()
    watching = next(one for one in style.desks if one.id == "watching")
    assert watching.format == "watch_grid"
    item = facts(kind="video", minutes=5)
    desk, reason = desk_for(item, {}, HOUSE_RULE, style)
    assert desk == "watching"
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


def test_merge_fragment_keeps_the_existing_anilist_claim_rows() -> None:
    document = style_document()
    assert len(document["desk_rules"]) == 2
    assert {row["desk"] for row in document["desk_rules"]} == {"watching"}
    assert json.loads(json.dumps(document["desk_rules"]))[0]["code"] == "desk.shape"
