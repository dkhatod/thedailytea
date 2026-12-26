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
    operation = spec["paths"]["/v1/papers/{paper_id}/editions"]["get"]
    schema = operation["responses"]["200"]["content"]["application/json"]["schema"]
    assert schema == {"$ref": "#/components/schemas/EditionListResponse"}
    props = spec["components"]["schemas"]["EditionListResponse"]["properties"]
    assert set(props) == {"items", "next_cursor"}


def test_compose_post_declares_compose_job_response() -> None:
    app = create_app(make_settings())
    spec = app.openapi()
    operation = spec["paths"]["/v1/papers/{paper_id}/editions"]["post"]
    for status in ("200", "202"):
        schema = operation["responses"][status]["content"]["application/json"]["schema"]
        assert schema == {"$ref": "#/components/schemas/ComposeJobResponse"}
    props = spec["components"]["schemas"]["ComposeJobResponse"]["properties"]
    from app.schemas.editions import ComposeJobResponse

    assert set(props) == set(ComposeJobResponse.model_fields) == {"job_id"}


def test_edition_cuts_declares_edition_cuts_response() -> None:
    app = create_app(make_settings())
    spec = app.openapi()
    operation = spec["paths"]["/v1/editions/{edition_id}/cuts"]["get"]
    schema = operation["responses"]["200"]["content"]["application/json"]["schema"]
    assert schema == {"$ref": "#/components/schemas/EditionCutsResponse"}
    schemas = spec["components"]["schemas"]
    assert set(schemas["EditionCutsResponse"]["properties"]) == {"items"}
    items = schemas["EditionCutsResponse"]["properties"]["items"]
    assert items["type"] == "array"
    assert items["items"] == {"$ref": "#/components/schemas/EditionCutEntry"}
    entry_props = schemas["EditionCutEntry"]["properties"]
    from app.schemas.edition_cuts import EditionCutEntry

    expected = {
        "section_key",
        "item_id",
        "item_version_id",
        "source_id",
        "title",
        "url",
        "reasons",
    }
    assert set(entry_props) == set(EditionCutEntry.model_fields) == expected


def test_picture_declares_webp_binary_media_type() -> None:
    app = create_app(make_settings())
    spec = app.openapi()
    content = spec["paths"]["/v1/items/{item_id}/picture"]["get"]["responses"]["200"]["content"]
    assert set(content) == {"image/webp"}
    assert content["image/webp"]["schema"] == {"type": "string", "format": "binary"}


def test_cutout_declares_webp_binary_media_type() -> None:
    app = create_app(make_settings())
    spec = app.openapi()
    content = spec["paths"]["/v1/items/{item_id}/cutout"]["get"]["responses"]["200"]["content"]
    assert set(content) == {"image/webp"}
    assert content["image/webp"]["schema"] == {"type": "string", "format": "binary"}


def test_readyz_declares_readyz_response() -> None:
    app = create_app(make_settings())
    spec = app.openapi()
    operation = spec["paths"]["/readyz"]["get"]
    for status in ("200", "503"):
        schema = operation["responses"][status]["content"]["application/json"]["schema"]
        assert schema == {"$ref": "#/components/schemas/ReadyzResponse"}
    assert "default" not in operation["responses"]
    props = spec["components"]["schemas"]["ReadyzResponse"]["properties"]
    from app.schemas.health import ReadyzResponse

    expected = {"database", "migration_head", "status"}
    assert set(props) == set(ReadyzResponse.model_fields) == expected


def test_every_json_2xx_response_declares_a_schema() -> None:
    app = create_app(make_settings())
    spec = app.openapi()
    methods = ("get", "put", "post", "delete", "patch", "options", "head", "trace")
    empty: list[str] = []
    for path, path_item in spec["paths"].items():
        if not isinstance(path_item, dict):
            continue
        for method, operation in path_item.items():
            if method not in methods or not isinstance(operation, dict):
                continue
            for status, response in operation.get("responses", {}).items():
                if not status.startswith("2") or not isinstance(response, dict):
                    continue
                content = response.get("content", {})
                if "application/json" not in content:
                    continue
                if not content["application/json"].get("schema"):
                    empty.append(f"{method.upper()} {path} {status}")
    assert empty == []
