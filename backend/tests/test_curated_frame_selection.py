"""Frame selection declaration: data-owned thresholds, frozen with the edition."""

from __future__ import annotations

from pathlib import Path

import pytest
from pydantic import ValidationError

from app.curated.contracts.style import Style
from app.curated.contracts.tokens import TokenSheet
from app.curated.styles import load_style, style_document
from tests.curated_minimal_style import magazine_style
from tests.frame_fixture import duplicate_sheet, frozen_frames


def test_shipped_style_declares_each_frame_selection_threshold() -> None:
    style = load_style()
    assert {frame.frame_id: frame.min_width_px for frame in style.frames} == {
        "a4": 700,
        "phone": 0,
    }


def test_frozen_edition_style_carries_the_same_declaration() -> None:
    style = load_style()
    frames = frozen_frames(style)
    assert [set(frame) for frame in frames] == [
        {"frame_id", "width_px", "height_px", "min_width_px"}
    ] * len(style.frames)
    assert {frame["frame_id"]: frame["min_width_px"] for frame in frames} == {
        frame.frame_id: frame.min_width_px for frame in style.frames
    }


def test_editing_only_the_sheet_threshold_changes_the_resolved_declaration(tmp_path: Path) -> None:
    def mutate(raw: dict) -> None:
        raw["grid"]["a4"]["min_width_px"] = 900

    sheet = TokenSheet.load(duplicate_sheet(tmp_path, mutate))
    resolved = sheet.apply({"frames": [{"frame_id": "a4"}, {"frame_id": "phone"}]})
    assert {frame["frame_id"]: frame["min_width_px"] for frame in resolved["frames"]} == {
        "a4": 900,
        "phone": 0,
    }


def test_unsorted_frames_are_accepted() -> None:
    document = style_document()
    document["frames"].reverse()
    style = Style.model_validate(document)
    assert [frame.frame_id for frame in style.frames] == [
        frame["frame_id"] for frame in document["frames"]
    ]


def test_one_frame_covering_zero_is_accepted() -> None:
    style = magazine_style()
    assert [(frame.frame_id, frame.min_width_px) for frame in style.frames] == [("a4", 0)]


def test_duplicate_thresholds_are_refused() -> None:
    document = style_document()
    for frame in document["frames"]:
        frame["min_width_px"] = 700
    with pytest.raises(ValidationError, match="thresholds must be unique"):
        Style.model_validate(document)


def test_exactly_one_frame_must_cover_zero() -> None:
    document = style_document()
    for index, frame in enumerate(document["frames"]):
        frame["min_width_px"] = 100 + index
    with pytest.raises(ValidationError, match="exactly one frame"):
        Style.model_validate(document)


def test_a_negative_threshold_is_refused() -> None:
    document = style_document()
    document["frames"][0]["min_width_px"] = -1
    with pytest.raises(ValidationError):
        Style.model_validate(document)


def test_a_frame_without_a_threshold_is_refused() -> None:
    document = style_document()
    del document["frames"][0]["min_width_px"]
    with pytest.raises(ValidationError):
        Style.model_validate(document)


def test_the_sheet_must_declare_every_grid_threshold(tmp_path: Path) -> None:
    sheet = duplicate_sheet(tmp_path, lambda raw: raw["grid"]["a4"].pop("min_width_px"))
    with pytest.raises(ValidationError):
        TokenSheet.load(sheet)
