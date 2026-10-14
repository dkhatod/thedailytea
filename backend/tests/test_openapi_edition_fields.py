"""The OpenAPI spec carries the edition reading fields (ADR-0010).

CI's drift check catches diffs against the committed spec; this test pins the
shape itself, so a spec that silently loses the fields fails here first.
"""

from __future__ import annotations

from app.main import create_app
from tests.test_main import make_settings

READING_FIELDS = (
    "type",
    "published_at",
    "source",
    "summary",
    "body",
    "author",
    "image",
)


def test_edition_item_entry_exposes_the_reading_fields() -> None:
    app = create_app(make_settings())
    spec = app.openapi()
    props = spec["components"]["schemas"]["EditionItemEntry"]["properties"]
    for field in READING_FIELDS:
        assert field in props, f"EditionItemEntry lost the {field!r} field"
