"""The edition response contract owner and its generated OpenAPI projection.

The edition route response DTOs have one typed source in the curated contracts package. Their
versioned JSON-schema extension and field set project through FastAPI's OpenAPI export, so a
contract change moves the generated spec and a stale committed pair fails the drift gate.
"""

from __future__ import annotations

import ast
import importlib
import os
import shutil
import sys
from pathlib import Path

from app.export_openapi import build_spec, render

ROOT = Path(__file__).resolve().parents[2]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from harness.core import proc  # noqa: E402  # pyrefly: ignore[missing-import]

SCHEMAS = ROOT / "backend/app/schemas"
CONTRACT_MODULE = "app.curated.contracts.edition_response"
RESPONSE_MODELS = (
    "SectionHeldBack",
    "SectionFill",
    "QuietSection",
    "EditionNote",
    "ComposeJobResponse",
    "EditionDetailResponse",
    "EditionPreviewResponse",
    "EditionItemEntry",
    "EditionSummary",
    "EditionListResponse",
    "EditionCutEntry",
    "EditionCutsResponse",
    "EditionLookupResponse",
    "WhyGap",
    "WhyReason",
    "WhyFact",
    "WhySource",
    "WhyItem",
    "WhyControl",
    "WhyOption",
    "WhyRules",
    "WhyStyle",
    "WhyLedger",
    "EditionWhyResponse",
    "VerifyFailureOut",
    "EditionVerifyResponse",
    "ProvenanceLinksOut",
    "ProvenanceItemOut",
    "EditionProvenanceResponse",
)
OWNED_SCHEMA_MODULES = (
    "editions.py",
    "edition_item.py",
    "edition_summary.py",
    "edition_cuts.py",
    "edition_lookup.py",
    "edition_why.py",
    "edition_verify.py",
)


def _contract():
    return importlib.import_module(CONTRACT_MODULE)


def test_every_edition_response_model_is_owned_by_the_curated_contract() -> None:
    contract = _contract()
    for name in RESPONSE_MODELS:
        model = getattr(contract, name)
        assert model.__module__ == CONTRACT_MODULE, (name, model.__module__)


def test_edition_routes_declare_the_contract_models_as_response_models() -> None:
    from app.api.v1 import edition_lookup, edition_verify, edition_why, editions

    contract = _contract()
    routes = {}
    for module in (editions, edition_lookup, edition_why, edition_verify):
        for route in module.router.routes:
            path = getattr(route, "path", "")
            if not path:
                continue
            if not path.startswith("/v1/"):
                path = "/v1" + path
            for method in getattr(route, "methods", set()):
                routes[(method, path)] = getattr(route, "response_model", None)
    expected = {
        ("POST", "/v1/papers/{paper_id}/editions"): "ComposeJobResponse",
        ("POST", "/v1/papers/{paper_id}/editions/preview"): "EditionPreviewResponse",
        ("GET", "/v1/papers/{paper_id}/editions"): "EditionListResponse",
        ("GET", "/v1/editions/{edition_id}"): "EditionDetailResponse",
        ("GET", "/v1/editions/{edition_id}/cuts"): "EditionCutsResponse",
        ("GET", "/v1/papers/{paper_id}/editions/by-number/{number}"): "EditionLookupResponse",
        ("GET", "/v1/editions/{edition_id}/why"): "EditionWhyResponse",
        ("GET", "/v1/editions/{edition_id}/verify"): "EditionVerifyResponse",
        ("GET", "/v1/editions/{edition_id}/provenance"): "EditionProvenanceResponse",
    }
    for key, name in expected.items():
        assert routes.get(key) is getattr(contract, name), (key, routes.get(key))


def test_edition_schema_modules_define_no_hand_response_models() -> None:
    for name in OWNED_SCHEMA_MODULES:
        tree = ast.parse((SCHEMAS / name).read_text(encoding="utf-8"))
        classes = [node.name for node in ast.walk(tree) if isinstance(node, ast.ClassDef)]
        assert classes == [], (name, classes)


def test_edition_response_contract_reads_no_app_layer_or_frontend_source() -> None:
    source = ROOT / "backend/app/curated/contracts/edition_response.py"
    text = source.read_text(encoding="utf-8")
    assert "frontend/" not in text
    assert "app.schemas" not in text and "app.api" not in text
    tree = ast.parse(text)
    for node in ast.walk(tree):
        if isinstance(node, ast.ImportFrom) and node.module:
            assert not node.module.startswith("app."), node.module


def test_edition_response_contract_version_marks_the_projected_schemas() -> None:
    contract = _contract()
    assert contract.EDITION_RESPONSE_VERSION == "1"
    schemas = build_spec()["components"]["schemas"]
    for name in RESPONSE_MODELS:
        schema = schemas[name]
        assert schema.get("x-contract") == "edition-response", name
        assert schema.get("x-contract-version") == contract.EDITION_RESPONSE_VERSION, name


def test_every_contract_field_and_required_flag_projects_into_openapi() -> None:
    contract = _contract()
    schemas = build_spec()["components"]["schemas"]
    for name in RESPONSE_MODELS:
        model = getattr(contract, name)
        schema = schemas[name]
        assert set(schema["properties"]) == set(model.model_fields), name
        required = {field for field, info in model.model_fields.items() if info.is_required()}
        assert set(schema.get("required", [])) == required, name


def _temp_spec(tree: Path) -> str:
    env = {**os.environ, "PYTHONPATH": str(tree / "backend")}
    code = (
        "import sys; from app.export_openapi import build_spec, render; "
        "sys.stdout.write(render(build_spec()))"
    )
    done = proc.run([sys.executable, "-c", code], cwd=tree, env=env, timeout=120)
    assert done.code == 0, done.stderr
    return str(done.stdout)


def test_a_seeded_contract_field_change_projects_into_openapi_and_stales_the_spec(
    tmp_path: Path,
) -> None:
    tree = tmp_path / "tree"
    shutil.copytree(
        ROOT / "backend/app",
        tree / "backend/app",
        ignore=shutil.ignore_patterns("__pycache__"),
    )
    committed = render(build_spec())
    source = tree / "backend/app/curated/contracts/edition_response.py"
    text = source.read_text(encoding="utf-8")
    anchor = "    paper_generation: int = 0\n"
    assert text.count(anchor) == 1
    source.write_text(
        text.replace(anchor, anchor + '    seeded_projection_field: str = ""\n'),
        encoding="utf-8",
    )
    fresh = _temp_spec(tree)
    assert "seeded_projection_field" in fresh
    assert "x-contract-version" in fresh
    assert fresh != committed
