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

# The stored placement (docs/composer-design.md §5.1). A reader draws where it
# is told, so these are part of the reading contract, not admin detail.
PLACEMENT_FIELDS = (
    "page",
    "row",
    "col",
    "col_span",
    "row_span",
    "block_key",
    "role",
    "part",
    "parts",
    "continues_on_page",
    "continued_from_page",
    "block_start",
    "block_end",
    "lines",
)

EDITION_PLACEMENT_FIELDS = ("page_count", "geometry", "type_spec", "composer_version")

# Identity the reader needs: attach the story (item_id) and anchor marks to the
# immutable version it prints (item_version_id). Losing either silently breaks
# commenting and the reader-to-notebook return context.
IDENTITY_FIELDS = ("item_id", "item_version_id")


def test_edition_item_entry_exposes_the_identity_fields() -> None:
    app = create_app(make_settings())
    spec = app.openapi()
    props = spec["components"]["schemas"]["EditionItemEntry"]["properties"]
    for field in IDENTITY_FIELDS:
        assert field in props, f"EditionItemEntry lost the {field!r} field"


def test_edition_item_entry_exposes_the_reading_fields() -> None:
    app = create_app(make_settings())
    spec = app.openapi()
    props = spec["components"]["schemas"]["EditionItemEntry"]["properties"]
    for field in READING_FIELDS:
        assert field in props, f"EditionItemEntry lost the {field!r} field"


def test_edition_item_entry_exposes_the_placement() -> None:
    app = create_app(make_settings())
    spec = app.openapi()
    props = spec["components"]["schemas"]["EditionItemEntry"]["properties"]
    for field in PLACEMENT_FIELDS:
        assert field in props, f"EditionItemEntry lost the {field!r} field"


def test_edition_detail_exposes_the_frozen_page() -> None:
    app = create_app(make_settings())
    spec = app.openapi()
    props = spec["components"]["schemas"]["EditionDetailResponse"]["properties"]
    for field in EDITION_PLACEMENT_FIELDS:
        assert field in props, f"EditionDetailResponse lost the {field!r} field"


def test_edition_list_declares_its_response_model() -> None:
    # The handler hand-builds its JSON (ETag + cache headers); without a
    # response_model the spec's 200 schema is {} and contract fuzzing
    # (nightly schemathesis) cannot check the list body at all. The model
    # must name exactly the wire shape the handler already sends.
    app = create_app(make_settings())
    spec = app.openapi()
    operation = spec["paths"]["/v1/profiles/{profile_id}/editions"]["get"]
    schema = operation["responses"]["200"]["content"]["application/json"]["schema"]
    assert schema == {"$ref": "#/components/schemas/EditionListResponse"}
    props = spec["components"]["schemas"]["EditionListResponse"]["properties"]
    assert set(props) == {"items", "next_cursor"}
