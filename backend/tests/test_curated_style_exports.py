"""The style's settings rows: one owner, data-only rows, clear refusals.

The settings surface draws sections and Looks straight from the style's rows. These tests hold
three promises: a row change alone reaches the generated frontend rows, the committed export is
exactly what the style produces, and a row with no description is refused by name.
"""

from __future__ import annotations

import importlib.util
from pathlib import Path
from typing import Any

import pytest
from pydantic import ValidationError

from app.curated.contracts.style import Style
from app.curated.styles import load_style, style_document

ROOT = Path(__file__).parents[2]
GENERATED = ROOT / "frontend" / "src" / "lib" / "settingsV5" / "generated" / "styleRows.ts"
EXPORTER = ROOT / "scripts" / "export_style_rows.py"


def _exporter() -> Any:
    spec = importlib.util.spec_from_file_location("export_style_rows", EXPORTER)
    assert spec is not None and spec.loader is not None
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


export = _exporter()


def _document() -> dict[str, Any]:
    return style_document()


def test_a_desk_row_and_its_word_reach_the_settings_rows_with_no_code_change() -> None:
    base = export.export(Style.model_validate(_document()))
    document = _document()
    document["labels"]["desk.how.fixture_section"] = "Fixture posts from a fixture feed"
    document["desks"].append(
        {
            "id": "fixture_section",
            "name": "Fixture section",
            "format": "briefing",
            "position": 99,
            "claim": [{"path": "facts.topics", "op": "has", "value": "fixtures"}],
        }
    )
    grown = export.export(Style.model_validate(document))
    assert (
        "{ id: 'fixture_section', name: 'Fixture section', format: 'briefing', "
        "how: 'Fixture posts from a fixture feed' }" in grown
    )
    assert grown != base


def test_editing_one_existing_desk_row_moves_the_export() -> None:
    document = _document()
    document["desks"][0]["name"] = "Substack notes"
    document["labels"]["desk.how.substack"] = "Posts from writers you follow"
    grown = export.export(Style.model_validate(document))
    assert (
        "{ id: 'substack', name: 'Substack notes', format: 'briefing', "
        "how: 'Posts from writers you follow' }" in grown
    )


def test_a_look_row_reaches_the_gallery_rows_with_no_code_change() -> None:
    base = export.export(Style.model_validate(_document()))
    document = _document()
    document["looks"].append(
        {
            "look_id": "fixture-look",
            "group": "Page",
            "name": "Fixture Look",
            "sentence": "A fixture palette",
            "stock": "#112233",
            "ink": "#ffffff",
            "accent": "#ff0000",
            "second": "#00ff00",
            "lead": "cover",
            "weight": 500,
        }
    )
    grown = export.export(Style.model_validate(document))
    assert (
        "{ id: 'fixture-look', name: 'Fixture Look', group: 'Page', "
        "sentence: 'A fixture palette', stock: '#112233', ink: '#ffffff', "
        "accent: '#ff0000', second: '#00ff00', lead: 'cover', weight: 500 }" in grown
    )
    assert grown != base


def test_two_desk_rows_move_together_and_leave_a_neighbour_alone() -> None:
    base = export.export(Style.model_validate(_document()))
    document = _document()
    for row in document["desks"]:
        if row["id"] == "news":
            row["name"] = "News Desk"
        if row["id"] == "practical":
            row["name"] = "How-tos"
    document["labels"]["desk.how.news"] = "Stories from your own feeds"
    document["labels"]["desk.how.practical"] = "Everyday instructions"
    grown = export.export(Style.model_validate(document))
    assert (
        "{ id: 'news', name: 'News Desk', format: 'briefing', "
        "how: 'Stories from your own feeds' }" in grown
    )
    assert (
        "{ id: 'practical', name: 'How-tos', format: 'briefing', "
        "how: 'Everyday instructions' }" in grown
    )
    neighbour = "{ id: 'local', name: 'Local', format: 'agenda', how: 'Events near you' }"
    assert neighbour in base
    assert neighbour in grown
    assert (
        "{ id: 'news', name: 'News', format: 'briefing', how: 'Articles from your sources' }"
        not in grown
    )


def test_a_desk_without_its_how_word_refuses_and_names_file_key_and_fix() -> None:
    document = _document()
    del document["labels"]["desk.how.news"]
    with pytest.raises(export.StyleRowsError) as raised:
        export.export(Style.model_validate(document))
    message = str(raised.value)
    assert "styles/magazine/words.json" in message
    assert "labels.desk.how.news" in message
    assert "Fix:" in message


def test_an_invalid_look_colour_is_refused_with_its_field() -> None:
    document = _document()
    document["looks"][0]["stock"] = "not-a-colour"
    with pytest.raises(ValidationError) as raised:
        Style.model_validate(document)
    assert "stock" in str(raised.value)


def test_a_label_with_a_control_character_exports_as_an_escaped_ts_literal() -> None:
    document = _document()
    document["labels"]["desk.how.news"] = "Line one\nLine two 'quoted'"
    grown = export.export(Style.model_validate(document))
    assert "how: \"Line one\\nLine two 'quoted'\"" in grown


def test_the_committed_rows_are_exactly_what_the_style_exports() -> None:
    expected = export.export(load_style())
    committed = GENERATED.read_text() if GENERATED.exists() else ""
    if committed != expected:
        for index, (before, after) in enumerate(
            zip(committed.splitlines(), expected.splitlines(), strict=False), start=1
        ):
            if before != after:
                pytest.fail(
                    f"styleRows.ts:{index} is stale\n"
                    f"  committed: {before}\n  style:     {after}\n"
                    "run `uv run python scripts/export_style_rows.py`"
                )
        pytest.fail(
            "styleRows.ts is stale (a line count differs) — "
            "run `uv run python scripts/export_style_rows.py`"
        )
    assert "export const DESKS" in committed
    assert "export const LOOKS" in committed
