"""Schema16 closed presentation layer: models, selection, digests and refusals."""

from __future__ import annotations

import pytest
from pydantic import ValidationError

from app.curated.contracts.presentation import (
    FurnitureRecipe,
    PaletteRailRecipe,
    PlateRecipe,
    Presentation,
    RowsRecipe,
    SectionPresentation,
    ShelfRecipe,
    SurfaceRecipe,
    TimelineRow,
    TitleRecipe,
    UndatedPolicy,
    merge_presentation_row,
    unsupported_presentation_features,
)
from app.curated.style_packs import PACKS, pack_style
from app.curated.styles import load_style


def test_presentation_models_are_closed_and_bound_designer_values() -> None:
    with_secret = {"schema_version": "16", "recipes": {}, "sheets": {}, "extra": 1}
    with pytest.raises(ValidationError):
        Presentation.model_validate(with_secret)
    for bad in (
        lambda: SurfaceRecipe.model_validate({"grain_pitch_px": 3.0}),
        lambda: SurfaceRecipe.model_validate({"fiber_alpha": 0.9}),
        lambda: PlateRecipe.model_validate({"clip_points": 12}),
        lambda: PlateRecipe.model_validate({"rotation_deg": 0.0}),
        lambda: PlateRecipe.model_validate({"shadow_opacity": 0.5}),
        lambda: PaletteRailRecipe.model_validate({"swatches": 9}),
        lambda: TimelineRow.model_validate({"undated": {"mode": "somewhere"}}),
    ):
        with pytest.raises(ValidationError):
            bad()


def test_presentation_digest_covers_rows_and_o_u_policy_and_merges_additively() -> None:
    base = load_style("magazine")
    assert base.presentation.schema_version == "16"
    assert "house_quiet_timeline" in base.presentation.recipes.timeline
    assert "house_shelf_absent" in base.presentation.recipes.shelf
    with pytest.raises(ValueError, match="already exists"):
        merge_presentation_row(
            base.presentation.model_dump(mode="json"),
            {
                "schema_version": "16",
                "presentation": {"recipes": {"surface": {"house_quiet_surface": {}}}},
            },
        )
    assert ShelfRecipe().enabled is False
    assert (
        SectionPresentation(
            sheet="a", surface="a", plate="a", title="a", rows="a", palette_rail="a", furniture="a"
        ).roles.row_title
        == "sheet-row-title"
    )
    from app.curated.contracts.presentation import presentation_digest

    refused = TimelineRow(undated=UndatedPolicy(mode="refuse"))
    tail = TimelineRow(undated=UndatedPolicy(mode="tail"))
    doc_refuse = base.presentation.model_copy(
        update={
            "recipes": base.presentation.recipes.model_copy(
                update={
                    "timeline": {
                        **base.presentation.recipes.timeline,
                        "house_quiet_timeline": refused,
                    }
                }
            )
        }
    )
    doc_tail = doc_refuse.model_copy(
        update={
            "recipes": doc_refuse.recipes.model_copy(
                update={"timeline": {**doc_refuse.recipes.timeline, "house_quiet_timeline": tail}}
            )
        }
    )
    selection = SectionPresentation(
        sheet="release_quiet_sheet",
        surface="release_surface",
        plate="release_plate",
        title="release_title",
        rows="release_rows",
        palette_rail="release_palette_rail",
        furniture="release_furniture",
    )
    assert presentation_digest(doc_refuse, selection) != presentation_digest(doc_tail, selection)


def test_slice_a_refuses_enabled_slice_b_c_features_and_reports_missing_names() -> None:
    style = pack_style(PACKS / "release_room")
    contract = __import__(
        "app.curated.style_packs", fromlist=["read_section_pack"]
    ).read_section_pack(PACKS / "release_room")[1]
    selected = contract.presentation
    assert selected is not None
    assert unsupported_presentation_features(style.presentation, selected) == ()
    loud_plate = style.presentation.model_copy(
        update={
            "recipes": style.presentation.recipes.model_copy(
                update={
                    "plate": {
                        **style.presentation.recipes.plate,
                        "release_plate": style.presentation.recipes.plate[
                            "release_plate"
                        ].model_copy(update={"field_enabled": True}),
                    }
                }
            )
        }
    )
    features = unsupported_presentation_features(loud_plate, selected)
    assert ("plate", "field") in features
    missing = selected.model_copy(update={"surface": "no_such_surface"})
    assert any(
        item[0] == "missing_recipe"
        for item in unsupported_presentation_features(style.presentation, missing)
    )
    assert TitleRecipe().overprint_enabled is False
    assert RowsRecipe().adaptive_columns is False
    assert FurnitureRecipe().shelf_enabled is False
