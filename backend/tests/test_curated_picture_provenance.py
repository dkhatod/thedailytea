from __future__ import annotations

from types import SimpleNamespace

import pytest
from pydantic import ValidationError

from app.curated.contracts.page_draw import Clip, ShapeGeometry
from app.curated.contracts.page_plan import Primitive
from app.curated.contracts.picture_provenance import (
    generated_art_problem,
    picture_class,
    proves_source,
)

from .curated_editor_fixtures import facts

GENERATED_SRC = (
    "data:image/svg+xml;charset=utf-8,"
    "%3Csvg%20xmlns%3D%22http%3A%2F%2Fwww.w3.org%2F2000%2Fsvg%22%2F%3E"
)


def _generated(**extra: object) -> Primitive:
    fields: dict[str, object] = {
        "type": "picture",
        "x_px": 0,
        "y_px": 0,
        "w_px": 100,
        "h_px": 20,
        "role": "ground",
        "src": GENERATED_SRC,
        "alt": "The inks this edition printed, in page order",
    }
    fields.update(extra)
    return Primitive.model_validate(fields)


def test_generated_paper_art_is_ground_furniture_and_owns_no_item() -> None:
    art = _generated()
    assert generated_art_problem(art) is None
    assert picture_class(art) == "generated"
    for extra in (
        {"item_id": "i1"},
        {"picture_item_id": "i1"},
        {"open_item_id": "i1"},
        {"role": "picture"},
        {"alt": None},
        {"alt": "   "},
    ):
        with pytest.raises(ValidationError):
            _generated(**extra)


def test_a_data_picture_never_pretends_to_be_a_source_photograph() -> None:
    for src in (
        "data:image/png;base64,AAAA",
        "data:image/svg+xml;base64,PHN2Zy8+",
        "data:image/svg+xml;utf8,%3Csvg%2F%3E",
        "DATA:image/svg+xml;base64,PHN2Zy8+",
        " data:image/png;base64,AAAA",
        "DATA:image/svg+xml;charset=utf-8,%3Csvg%2F%3E",
    ):
        with pytest.raises(ValidationError):
            Primitive(
                type="picture",
                x_px=0,
                y_px=0,
                w_px=100,
                h_px=20,
                role="ground",
                src=src,
                alt="A generated chart",
            )
        assert picture_class(SimpleNamespace(type="picture", src=src)) == "other"


def test_generated_art_carries_no_photographic_clip_or_treatment() -> None:
    with pytest.raises(ValidationError):
        _generated(clip=Clip(shape=ShapeGeometry(kind="circle", cx=5, cy=5, r=2, fill="ink")))


def test_a_source_photograph_is_classified_separately_from_generated_art() -> None:
    source = Primitive(
        type="picture",
        x_px=0,
        y_px=0,
        w_px=100,
        h_px=20,
        role="picture",
        src="https://example.test/p.jpg",
        picture_item_id="i1",
        alt="A plate",
    )
    assert picture_class(source) == "source"
    assert picture_class(_generated()) == "generated"
    assert (
        picture_class(Primitive(type="rule", x_px=0, y_px=0, w_px=10, h_px=1, role="rule"))
        == "other"
    )


def test_a_source_picture_proves_its_exact_asset_address_against_its_owner() -> None:
    item = facts("i1", picture=True)
    pool = {"i1": item}
    assert proves_source("https://example.test/p.jpg", "i1", pool)
    assert not proves_source("https://example.test/other.jpg", "i1", pool)
    assert not proves_source("https://example.test/p.jpg", "i2", pool)
    assert not proves_source(GENERATED_SRC, "i1", pool)
    assert not proves_source("https://example.test/p.jpg", None, pool)
