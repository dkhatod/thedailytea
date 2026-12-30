"""How a picture is shown is data: one vocabulary entry, one predicate, one style row.

ADR-0113 §3 and its proof of the foundation: a treatment added as data is chosen with a
reason, and a picture no row earns prints plainly. The real bytes are the eye study's leads,
so the row that fires on a real frame is stated on a frame the owner has looked at.
"""

from __future__ import annotations

from datetime import UTC, datetime

from app.core.picture_quality import measure
from app.curated.contracts.facts import Creator, ItemFacts, Length, When
from app.curated.contracts.form_route import FormPredicate
from app.curated.contracts.picture_facts import PictureCapacity, PicturePalette
from app.curated.contracts.picture_scale import PictureTreatment
from app.curated.contracts.picture_shape import PictureShape
from app.curated.contracts.picture_treatment import (
    DEFAULT_TREATMENT,
    PictureTreatmentRow,
    choose_treatment,
)
from app.curated.flow import picture_moves
from app.curated.styles import load_style
from tests.curated_picture_fixtures import stated_picture
from tests.private_study import bytes_of

PANORAMA = "4452fbb5a6e7.jpg"  # a real 4.4:1 frame from the study: a strip, not a plate
VERGE = "1cf10eb0cea4.jpg"  # the Verge's acid-yellow illustration: loud, near-square
WHEN = When(at=datetime(2026, 12, 1, 7, 0, tzinfo=UTC), kind="published")


def item_with(name: str, kind: str | None = "photograph") -> ItemFacts:
    """One item whose lead picture carries the palette and shape the real desk measured."""
    quality = measure(bytes_of(name))
    assert quality is not None
    return ItemFacts.model_validate(
        {
            "schema_version": "1",
            "item_id": "n1",
            "version_id": "n1@1",
            "source_id": "s1",
            "kind": "article",
            "title": "The car that sees the road",
            "creator": Creator(creator_id="c1", name="Harbour Notes"),
            "when": WHEN,
            "language": "en",
            "text_extent": "full",
            "length": Length(value=9, unit="read", source="counted"),
            "picture": stated_picture(
                url=f"https://example.test/{name}",
                kind=kind,  # type: ignore[arg-type]
                capacity=PictureCapacity(
                    px_w=quality.px_w,
                    px_h=quality.px_h,
                    shape=PictureShape(
                        aspect=round(quality.px_w / quality.px_h, 3),
                        stated=True,
                    ),
                ),
                palette=PicturePalette.model_validate(quality.palette),
            ),
        }
    )


def test_the_style_states_a_row_for_every_treatment_it_allows() -> None:
    """The News vocabulary is style data: one row per move, and the plain column last."""
    style = load_style()
    rows = style.picture_treatments
    assert rows, "the pictures fragment must load"
    treatments = {row.treatment for row in rows}
    assert treatments <= set(PictureTreatment.__args__)  # type: ignore[attr-defined]
    assert "column" in treatments
    assert {row.code for row in rows} >= {"picture.column", "picture.plate", "picture.pair"}


def test_a_treatment_is_chosen_by_a_fact_with_a_reason() -> None:
    """The falsifier: one predicate, one row, and the picture is shown that way and says why."""
    item = item_with(PANORAMA)
    shape = item.picture.facts.capacity.shape if item.picture else None
    aspect = shape.aspect if shape is not None else None
    assert aspect is not None and aspect >= 2.0
    rows = (
        PictureTreatmentRow(
            treatment="strip",
            when=(
                FormPredicate(
                    path="facts.picture.facts.capacity.shape.aspect", op="gte", value=2.0
                ),
            ),
            code="picture.panorama",
            rank=5,
        ),
    )
    treatment, reason = choose_treatment(rows, item)
    assert treatment == "strip"
    assert reason is not None
    assert reason.code == "picture.panorama"
    assert reason.params["treatment"] == "strip"


def test_a_row_that_does_not_hold_falls_to_the_column() -> None:
    """A picture no row earns prints plainly, and the caller states that rather than a move."""
    item = item_with(VERGE)
    rows = (
        PictureTreatmentRow(
            treatment="duotone",
            when=(FormPredicate(path="facts.picture.facts.palette.chroma", op="lte", value=0.01),),
            code="picture.monochrome",
        ),
    )
    treatment, reason = choose_treatment(rows, item)
    assert (treatment, reason) == (DEFAULT_TREATMENT, None)


def test_a_place_narrows_a_row_to_the_moment_it_speaks_of() -> None:
    """A pair is two pictures the author set together: the same row is silent elsewhere."""
    item = item_with(PANORAMA)
    rows = (PictureTreatmentRow(treatment="pair", at="adjacent", code="picture.pair"),)
    assert choose_treatment(rows, item, place="adjacent")[0] == "pair"
    assert choose_treatment(rows, item, place="section_break")[0] == DEFAULT_TREATMENT


def test_the_page_style_chooses_a_move_on_the_real_panorama() -> None:
    """On the real frame the loaded style states a move, not a desk's name."""
    treatment, reason = choose_treatment(load_style().picture_treatments, item_with(PANORAMA))
    assert reason is not None, "a row of the style earns this picture"
    assert treatment == reason.params["treatment"]
    assert reason.kind == "art"


def test_edition_one_draws_only_the_column_though_the_style_states_more() -> None:
    """D80: the vocabulary is wider than this edition; the gate is the build, not the style."""
    style = load_style()
    stated = {row.treatment for row in style.picture_treatments}
    assert {"plate", "strip", "loupe", "pair"} <= stated, "the style still states every move"
    treatment, reason = picture_moves.picture_treatment(style, item_with(PANORAMA))
    assert treatment == "column", "a strip-shaped panorama still prints in the column"
    assert reason is not None and reason.code == "picture.column"


def test_a_row_the_page_cannot_draw_is_never_chosen() -> None:
    """A style row that would pick `strip` is filtered out before the chooser sees it."""
    item = item_with(PANORAMA)
    rows = (
        PictureTreatmentRow(
            treatment="strip",
            when=(
                FormPredicate(
                    path="facts.picture.facts.capacity.shape.aspect", op="gte", value=1.9
                ),
            ),
            code="picture.strip",
            rank=99,
        ),
        PictureTreatmentRow(treatment="column", code="picture.column"),
    )
    gated = load_style().model_copy(update={"picture_treatments": rows})
    treatment, reason = picture_moves.picture_treatment(gated, item)
    assert treatment == "column", "the gate keeps a Phase 2 move off the page"
    assert reason is not None and reason.code == "picture.column"
