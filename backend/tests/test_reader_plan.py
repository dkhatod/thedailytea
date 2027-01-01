"""The reader's page-plan wire: projection, per-page split, precompressed bytes.

The reader draws the projected wire types `ReaderPagePlan`, `ReaderPage` and
`ReaderPrimitive` from the generated `frontend/src/lib/curated/page-plan-wire.ts`.
Everything else a stored plan carries (the ledger, findings, the critic's score,
provenance, the page's fit records) belongs to the judge/critic view and stays on
the stored `PagePlan`, `Page` and `Primitive` types. This file pins the server's
projection to the wire types, asserts what is dropped, and proves the split and the
precompressed bytes answer the same document. The rendered-DOM equality is
`frontend/src/lib/curated/wire-identity.render.test.ts`, which reads the fixture pinned
here.
"""

from __future__ import annotations

import ast
import gzip
import hashlib
import json
import re
from pathlib import Path
from typing import Any

import pytest

from app.services import reader_plan

ROOT = Path(__file__).resolve().parents[2]
WIRE_TS = ROOT / "frontend/src/lib/curated/page-plan-wire.ts"
CONTRACT = ROOT / "backend/app/curated/contracts/page_plan.py"
LEAD = ROOT / "frontend/src/lib/curated/fixtures/lead.json"
READER_FIXTURE = ROOT / "frontend/src/lib/curated/fixtures/lead-reader.json"


def interface_fields(name: str) -> list[str]:
    """The top-level property names of one TypeScript interface in the generated wire."""
    text = WIRE_TS.read_text()
    start = text.index(f"export interface {name}")
    at = text.index("{", start)
    fields: list[str] = []
    extends = re.search(r"\bextends\s+([^{]+)", text[start:at])
    if extends:
        for base in extends.group(1).split(","):
            fields.extend(interface_fields(base.strip()))
    depth = 0
    end = at
    while end < len(text):
        if text[end] == "{":
            depth += 1
        elif text[end] == "}":
            depth -= 1
            if depth == 0:
                break
        end += 1
    body = text[at + 1 : end]
    depth = 0
    for line in body.splitlines():
        if depth == 0:
            match = re.match(r"\s*([a-z_][a-z0-9_]*)\??:", line)
            if match:
                fields.append(match.group(1))
        depth += line.count("{") - line.count("}") + line.count("[") - line.count("]")
    return fields


def contract_fields(class_name: str) -> set[str]:
    """The annotated fields of one contract class in contracts/page_plan.py."""
    tree = ast.parse(CONTRACT.read_text())
    for node in tree.body:
        if isinstance(node, ast.ClassDef) and node.name == class_name:
            return {
                stmt.target.id
                for stmt in node.body
                if isinstance(stmt, ast.AnnAssign) and isinstance(stmt.target, ast.Name)
            }
    raise AssertionError(f"no class {class_name} in {CONTRACT}")


def reader_sources() -> list[Path]:
    """The reader's own code (no tests, no development review station)."""
    curated = ROOT / "frontend/src/lib/curated"
    reader = ROOT / "frontend/src/lib/reader"
    paths: list[Path] = []
    for base in (curated, reader):
        for path in base.rglob("*"):
            if path.suffix not in {".svelte", ".ts"} or path.name.endswith(".test.ts"):
                continue
            if "review" in path.parts:
                continue
            paths.append(path)
    return paths


def strip_comments(text: str) -> str:
    text = re.sub(r"/\*.*?\*/", "", text, flags=re.S)
    return re.sub(r"//[^\n]*", "", text)


def accesses() -> tuple[set[str], set[str], set[str]]:
    """The fields the reader's code reads on a plan, a page and a primitive."""
    prim, page, plan = set(), set(), set()
    for path in reader_sources():
        text = strip_comments(path.read_text())
        prim |= set(re.findall(r"\b(?:primitive|p|prim)\.([a-z_][a-z0-9_]*)", text))
        page |= set(re.findall(r"\bpage\??\.([a-z_][a-z0-9_]*)", text))
        plan |= set(re.findall(r"\bplan\??\.([a-z_][a-z0-9_]*)", text))
    return prim, page, plan


def load_lead() -> dict[str, Any]:
    return json.loads(LEAD.read_text())


def test_the_projection_keeps_the_refs_and_blocks_the_reader_reads() -> None:
    """`seenItemIds` reads page.refs and `mapFramePage` reads page.blocks; keep both projected."""
    lead = load_lead()
    page = lead["pages"][0]
    page["refs"] = {"d-reading-r1": page["n"]}
    projected = reader_plan.reader_plan(lead)
    assert projected["pages"][0]["refs"] == {"d-reading-r1": page["n"]}
    assert projected["pages"][0].get("blocks") == page.get("blocks")


def test_the_projection_is_pinned_to_the_reader_wire_types() -> None:
    """The wire keeps exactly the fields the reader's wire types declare."""
    assert set(interface_fields("ReaderPagePlan")) == set(reader_plan.READER_PLAN_FIELDS), (
        "the reader wire's top-level keys drifted from page-plan.ts `ReaderPagePlan`"
    )
    assert set(interface_fields("ReaderPage")) == set(reader_plan.READER_PAGE_FIELDS), (
        "the reader wire's page keys drifted from page-plan.ts `ReaderPage`"
    )
    assert set(interface_fields("ReaderPrimitive")) == set(reader_plan.READER_PRIMITIVE_FIELDS), (
        "the reader wire's primitive keys drifted from page-plan.ts `ReaderPrimitive`"
    )

    assert contract_fields("PagePlan") <= set(interface_fields("PagePlan"))
    assert contract_fields("Page") <= set(interface_fields("Page"))
    assert contract_fields("Primitive") <= set(interface_fields("Primitive"))
    assert set(reader_plan.DROPPED_PLAN_FIELDS) <= set(interface_fields("PagePlan"))
    assert set(reader_plan.DROPPED_PAGE_FIELDS) <= set(interface_fields("Page"))
    assert set(reader_plan.DROPPED_PRIMITIVE_FIELDS) <= set(interface_fields("Primitive"))
    assert not (set(reader_plan.DROPPED_PLAN_FIELDS) & set(interface_fields("ReaderPagePlan")))
    assert not (set(reader_plan.DROPPED_PAGE_FIELDS) & set(interface_fields("ReaderPage")))
    assert not (
        set(reader_plan.DROPPED_PRIMITIVE_FIELDS) & set(interface_fields("ReaderPrimitive"))
    )

    primitive_keys = set(interface_fields("Primitive"))
    page_keys = set(interface_fields("Page"))
    plan_keys = set(interface_fields("PagePlan"))
    prim_read, page_read, plan_read = accesses()
    assert prim_read & primitive_keys == set(reader_plan.READER_PRIMITIVE_FIELDS), (
        "a primitive field the reader's code reads is not on the wire (or one it never reads is)"
    )
    assert page_read & page_keys == set(reader_plan.READER_PAGE_FIELDS)
    # `schema_version` travels as the plan's own version even though no component reads it.
    assert plan_read & plan_keys == set(reader_plan.READER_PLAN_FIELDS) - {"schema_version"}


def test_the_projection_drops_the_judge_view_fields() -> None:
    """The ledger, findings, score and fit records stay on the server's judge view."""
    full = load_lead()
    full.pop("frame_box", None)
    full.pop("style_id", None)
    full["ledger"] = {"entries": [{"key": "value"}]}
    full["findings"] = [{"kind": "fit", "code": "hole", "params": {}}]
    full["score"] = {"flatplan": {"badness": 1.0}}
    full["badness"] = 1.25
    full["scale_step"] = 0.91
    full["provenance"] = {"engine": "curated"}
    full["printed_bodies"] = {"item": {"item_id": "item"}}
    page = full["pages"][0]
    page["slack_px"] = 42
    page["fit"] = [{"step": 1, "code": "tight"}]
    page["desk"] = "front"
    page["shape"] = "text|2|1|body"
    page["reasons"] = [{"kind": "art", "code": "ground", "params": {}}]
    page["finding"] = {"kind": "fit", "code": "hole", "params": {}}
    page["rids"] = ["row-1"]
    page["feats"] = ["feature-1"]
    page["air"] = True
    page["continued_from"] = 1
    page["continued_on"] = 3
    before = json.dumps(full, sort_keys=True)

    projected = reader_plan.reader_plan(full)

    assert json.dumps(full, sort_keys=True) == before, "the projection mutates the stored plan"
    optional = {"frame_box", "style_id"}
    assert set(projected) == set(reader_plan.READER_PLAN_FIELDS) - optional
    full["frame_box"] = {"width_px": 794, "height_px": 1123}
    full["style_id"] = "magazine"
    carried = reader_plan.reader_plan(full)
    assert set(carried) == set(reader_plan.READER_PLAN_FIELDS)
    assert carried["frame_box"] == {"width_px": 794, "height_px": 1123}
    assert carried["style_id"] == "magazine"
    assert projected["page_count"] == len(full["pages"])
    for dropped in reader_plan.DROPPED_PLAN_FIELDS:
        assert dropped not in projected, f"the reader wire leaked the judge field {dropped!r}"
    for projected_page in projected["pages"]:
        assert set(projected_page) <= set(reader_plan.READER_PAGE_FIELDS)
        for dropped in reader_plan.DROPPED_PAGE_FIELDS:
            assert dropped not in projected_page, f"a page leaked {dropped!r}"
        reference = projected_page["primitives"][0]
        assert set(reference) <= set(reader_plan.READER_PRIMITIVE_FIELDS)
        for dropped in reader_plan.DROPPED_PRIMITIVE_FIELDS:
            assert dropped not in reference, f"a primitive leaked {dropped!r}"


def test_the_split_answers_one_page_identically() -> None:
    """A page slice draws the same page as the full projected plan."""
    projected = reader_plan.reader_plan(load_lead())
    assert reader_plan.slice_plan(projected, None) == projected

    for page in projected["pages"]:
        sliced = reader_plan.slice_plan(projected, page["n"])
        assert sliced is not None
        assert sliced["pages"] == [page]
        assert sliced["page_count"] == projected["page_count"]
        for key in (
            "schema_version",
            "edition_id",
            "frame_id",
            "palette",
            "print_palette",
            "native_face",
        ):
            assert sliced.get(key) == projected.get(key)
        assert sliced["reading_order"] == [
            ref for ref in projected.get("reading_order", []) if ref["page_n"] == page["n"]
        ]
    assert reader_plan.slice_plan(projected, 999) is None


def test_precompression_is_deterministic_and_etagged() -> None:
    """Gzip bytes and their ETag are fixed at publish, not chosen per request."""
    plan = load_lead()
    first = reader_plan.wire_artifacts(plan)
    second = reader_plan.wire_artifacts(plan)
    assert first == second, "the precompressed bytes are not deterministic"
    assert set(first) == {0} | {page["n"] for page in plan["pages"]}
    for page_n, artifact in first.items():
        body = reader_plan.wire_body(plan, None if page_n == 0 else page_n)
        assert gzip.decompress(artifact.gzip) == body
        assert artifact.etag == '"' + hashlib.sha256(artifact.gzip).hexdigest() + '"'
        assert len(artifact.gzip) < len(body)
    assert reader_plan.etag_for(reader_plan.wire_body(plan, 1)) != first[1].etag


def test_pre_custody_picture_rendition_stays_off_the_wire_and_verifies() -> None:
    """A frozen pre-custody plan/wire keeps its old projection bytes and verifies.

    Before edition custody the stored plan's picture_rendition (old w/h/box fields)
    was dropped from the reader wire. Old frozen wire slices were written without that key;
    the projection must keep dropping it until a rendition states stored/missing.
    """
    from app.services.artifact_verify import verify_wire_plan_correspondence

    edition_id = "00000000-0000-4000-8000-000000000123"
    primitive = {
        "type": "picture",
        "role": "picture",
        "x_px": 0,
        "y_px": 0,
        "w_px": 100,
        "h_px": 80,
        "src": "https://example.test/photo.jpg",
        "alt": "A photograph",
        "picture_rendition": {
            "w_px": 1500,
            "h_px": 1000,
            "box_px": [100, 80],
            "content_box": None,
        },
    }
    plan = {
        "schema_version": "15",
        "edition_id": edition_id,
        "frame_id": "a4",
        "pages": [{"n": 1, "role": "body", "primitives": [primitive]}],
    }
    old_primitive = {key: value for key, value in primitive.items() if key != "picture_rendition"}
    old_projection = reader_plan.reader_plan(
        {
            **plan,
            "pages": [{"n": 1, "role": "body", "primitives": [old_primitive]}],
        }
    )
    projected = reader_plan.reader_plan(plan)
    assert "picture_rendition" not in projected["pages"][0]["primitives"][0]
    assert reader_plan.wire_body(plan) == reader_plan.json_bytes(old_projection)
    frozen_wires = reader_plan.wire_artifacts(old_projection)
    rows = [
        {"frame_id": "a4", "page_n": page_n, "gzip": artifact.gzip, "etag": artifact.etag}
        for page_n, artifact in frozen_wires.items()
    ]
    assert verify_wire_plan_correspondence({"a4": plan}, rows) == []


@pytest.mark.parametrize(
    "rendition",
    [
        {
            "w_px": 1500,
            "h_px": 1000,
            "box_px": [100, 80],
            "content_box": None,
            "state": "stored",
            "digest": "a" * 64,
            "source_digest": "b" * 64,
            "transform": "rendition-v1",
            "media_type": "image/webp",
            "stored_px": [480, 320],
        },
        {
            "w_px": 1500,
            "h_px": 1000,
            "box_px": [100, 80],
            "content_box": None,
            "state": "missing",
            "digest": None,
            "source_digest": "b" * 64,
            "transform": None,
            "media_type": None,
            "stored_px": None,
        },
    ],
)
def test_edition_bound_picture_rendition_travels_and_verifies_on_the_wire(
    rendition: dict[str, Any],
) -> None:
    from app.services.artifact_verify import verify_wire_plan_correspondence

    edition_id = "00000000-0000-4000-8000-000000000123"
    primitive = {
        "type": "picture",
        "role": "picture",
        "x_px": 0,
        "y_px": 0,
        "w_px": 100,
        "h_px": 80,
        "src": "https://example.test/photo.jpg",
        "alt": "A photograph",
        "picture_rendition": rendition,
    }
    plan = {
        "schema_version": "15",
        "edition_id": edition_id,
        "frame_id": "a4",
        "pages": [{"n": 1, "role": "body", "primitives": [primitive]}],
    }
    projected = reader_plan.reader_plan(plan)
    assert projected["pages"][0]["primitives"][0]["picture_rendition"] == rendition
    wires = reader_plan.wire_artifacts(plan)
    rows = [
        {"frame_id": "a4", "page_n": page_n, "gzip": artifact.gzip, "etag": artifact.etag}
        for page_n, artifact in wires.items()
    ]
    assert verify_wire_plan_correspondence({"a4": plan}, rows) == []


def test_the_committed_reader_fixture_matches_the_projection() -> None:
    """The DOM equality test reads a fixture this projection owns; it may not drift."""
    projected = reader_plan.reader_plan(load_lead())
    expected = {
        "full": projected,
        "pages": [reader_plan.slice_plan(projected, page["n"]) for page in projected["pages"]],
    }
    committed = json.loads(READER_FIXTURE.read_text())
    assert committed == expected, (
        "lead-reader.json is stale; regenerate it with: "
        "uv run python backend/app/services/reader_plan.py --write"
    )


def test_the_committed_reader_fixture_carries_no_judge_fields() -> None:
    """The real projected full and slice fixture dropped every judge field."""
    document = json.loads(READER_FIXTURE.read_text())
    for plan in (document["full"], *document["pages"]):
        assert not (set(plan) & set(reader_plan.DROPPED_PLAN_FIELDS))
        for page in plan["pages"]:
            assert not (set(page) & set(reader_plan.DROPPED_PAGE_FIELDS))
            for primitive in page["primitives"]:
                assert not (set(primitive) & set(reader_plan.DROPPED_PRIMITIVE_FIELDS))


def test_only_the_composition_doc_states_the_plan_schema_version() -> None:
    """The plan schema version has one docs owner; other pages link to it."""
    from app.curated.contracts.common import SCHEMA_VERSION

    owner = (ROOT / "docs/composition-engine.md").read_text()
    assert re.search(rf"schema_version`?\s*(?:is\s+)?`?{re.escape(SCHEMA_VERSION)}\b", owner), (
        f"docs/composition-engine.md does not state schema_version {SCHEMA_VERSION}"
    )
    for doc in ("docs/product.md", "docs/terminology.md", "docs/extension-seams.md"):
        text = (ROOT / doc).read_text()
        assert not re.search(r"schema_version`?\s*(?:is\s+)?`?\d+\b", text), (
            f"{doc} duplicates the plan schema version owned by docs/composition-engine.md"
        )


def test_the_reader_schema_marks_absent_projection_fields_optional() -> None:
    """OpenAPI documents absent fields as nullable, not as defaults the wire never sends."""
    from app.schemas.page_plans import ReaderEditionPlanResponse, ReaderPage, ReaderPagePlan

    minimal = {
        "schema_version": "15",
        "edition_id": "e",
        "frame_id": "a4",
        "palette": load_lead()["palette"],
        "pages": [{"n": 1, "role": "body", "primitives": []}],
    }
    projected = reader_plan.reader_plan(minimal)
    assert set(projected["pages"][0]) == {"n", "role", "primitives"}
    envelope = {
        "edition_id": "e",
        "frame_id": "a4",
        "schema_version": "15",
        "page_plan": projected,
    }
    model = ReaderEditionPlanResponse.model_validate(envelope)
    page = model.page_plan.pages[0]
    assert page.model_dump(exclude_none=True) == projected["pages"][0]
    for name in ("section", "stock", "palette", "blocks", "refs"):
        field = ReaderPage.model_fields[name]
        assert not field.is_required(), name
        assert field.default is None, f"ReaderPage.{name} documents a default the projection omits"
    order = ReaderPagePlan.model_fields["reading_order"]
    assert not order.is_required() and order.default is None


def test_the_plan_envelope_splice_matches_canonical_json_bytes() -> None:
    edition_id = "0a1b2c3d-4e5f-6071-8293-a4b5c6d7e8f9"
    frame = 'a"b\\c\né'
    plan = {
        "schema_version": "15",
        "frame_id": "a4",
        "pages": [{"n": 1, "role": "body", "primitives": []}],
        "weird": 'quote"\n\\é',
    }
    page_plan = reader_plan.json_bytes(plan)
    assert reader_plan.plan_envelope_bytes(edition_id, frame, page_plan) == (
        reader_plan.json_bytes(
            {
                "edition_id": edition_id,
                "frame_id": frame,
                "schema_version": "15",
                "page_plan": plan,
            }
        )
    )
    numeric = {**plan, "schema_version": 15}
    assert reader_plan.plan_envelope_bytes(
        edition_id, frame, reader_plan.json_bytes(numeric)
    ) == reader_plan.json_bytes(
        {
            "edition_id": edition_id,
            "frame_id": frame,
            "schema_version": "15",
            "page_plan": numeric,
        }
    )
    absent = {key: value for key, value in plan.items() if key != "schema_version"}
    assert reader_plan.plan_envelope_bytes(
        edition_id, frame, reader_plan.json_bytes(absent)
    ) == reader_plan.json_bytes(
        {
            "edition_id": edition_id,
            "frame_id": frame,
            "schema_version": "",
            "page_plan": absent,
        }
    )
    escaped = {**plan, "schema_version": '1"4\\\n'}
    assert reader_plan.plan_envelope_bytes(
        edition_id, frame, reader_plan.json_bytes(escaped)
    ) == reader_plan.json_bytes(
        {
            "edition_id": edition_id,
            "frame_id": frame,
            "schema_version": escaped["schema_version"],
            "page_plan": escaped,
        }
    )
    escaped_tail = {"pages": [], "schema_version": '1"4\\\n'}
    assert reader_plan.plan_envelope_bytes(
        edition_id, frame, reader_plan.json_bytes(escaped_tail)
    ) == reader_plan.json_bytes(
        {
            "edition_id": edition_id,
            "frame_id": frame,
            "schema_version": escaped_tail["schema_version"],
            "page_plan": escaped_tail,
        }
    )
    for bad in (b"not json", b"[]", b'"str"', b"null"):
        with pytest.raises(ValueError):
            reader_plan.plan_envelope_bytes(edition_id, frame, bad)


def test_canonical_envelope_splice_reads_schema_version_without_parsing_the_plan(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    edition_id = "0a1b2c3d-4e5f-6071-8293-a4b5c6d7e8f9"
    frame = "phone"
    plan = {
        "edition_id": edition_id,
        "frame_id": frame,
        "native_face": None,
        "page_count": 2,
        "pages": [{"n": 1, "role": "body", "primitives": []}],
        "palette": {"ink": "#000"},
        "print_palette": None,
        "reading_order": None,
        "schema_version": "15",
    }
    page_plan = reader_plan.json_bytes(plan)
    original = reader_plan.json.loads
    calls: list[bytes] = []

    def counting(value: bytes) -> Any:
        calls.append(value)
        return original(value)

    monkeypatch.setattr(reader_plan.json, "loads", counting)
    envelope = reader_plan.plan_envelope_bytes(edition_id, frame, page_plan)
    assert envelope == reader_plan.json_bytes(
        {
            "edition_id": edition_id,
            "frame_id": frame,
            "schema_version": "15",
            "page_plan": plan,
        }
    )
    assert calls == []


def test_wire_correspondence_rejects_a_slice_moved_to_another_page() -> None:
    from app.services.artifact_verify import verify_wire_plan_correspondence

    plan = {
        "schema_version": "16",
        "frame_id": "a4",
        "pages": [
            {"n": n, "primitives": [{"type": "text", "lines": [f"page {n}"]}]} for n in (1, 2)
        ],
    }
    wires = reader_plan.wire_artifacts(plan)
    rows = [
        {"frame_id": "a4", "page_n": page_n, "gzip": one.gzip, "etag": one.etag}
        for page_n, one in sorted(wires.items())
    ]
    assert verify_wire_plan_correspondence({"a4": plan}, rows) == []
    swapped = [{**row, "gzip": wires[2].gzip} if row["page_n"] == 1 else row for row in rows]
    failures = verify_wire_plan_correspondence({"a4": plan}, swapped)
    assert [(one.code, one.page_n) for one in failures] == [("wire_mismatch", 1)]


def test_the_plan_router_declares_no_duplicate_tag() -> None:
    """The editions router adds the tag; repeating it here emitted ["editions", "editions"]."""
    from app.api.v1.edition_plan import router as plan_router

    assert all(not getattr(route, "tags", None) for route in plan_router.routes)
