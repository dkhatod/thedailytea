"""The live docs must describe the source API this tree actually mounts (S23 truth witness).

A 2026-12-22 docs commit copied a discriminated `POST /v1/sources` contract from an unmerged
branch into `docs/api-errors.md`, `docs/plugins.md` and `docs/user-flows.md`. At this base the
API mounts only the four per-type add routes and `PUT /v1/sources/{source_id}/tags`; no handler
strips a `type` discriminator. The citation sweep now catches the unmounted route; this focused
witness holds the positive prose claims and the route-citation gate to the same truth.
"""

from __future__ import annotations

import importlib.util
import json
import sys
from pathlib import Path
from typing import Any

import pytest

ROOT = Path(__file__).resolve().parents[2]
PER_TYPE_ADD_ROUTES = (
    "/v1/sources/substack",
    "/v1/sources/feed",
    "/v1/sources/plugin",
    "/v1/sources/recipe",
)


def _doc(name: str) -> str:
    return (ROOT / "docs" / name).read_text(encoding="utf-8")


def _write(root: Path, rel: str, text: str) -> None:
    path = root / rel
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(text, encoding="utf-8")


def _route_doc(root: Path, line: str) -> None:
    _write(root, "docs/live.md", f"# Live\n\n{line}\n")


@pytest.fixture(scope="module")
def check() -> Any:
    spec = importlib.util.spec_from_file_location(
        "check_doc_citations_for_route_truth", ROOT / "scripts" / "check_doc_citations.py"
    )
    assert spec and spec.loader
    module = importlib.util.module_from_spec(spec)
    sys.modules[spec.name] = module
    spec.loader.exec_module(module)
    return module


def test_source_docs_drop_the_false_discriminated_collection_contract() -> None:
    api_errors = _doc("api-errors.md")
    plugins = _doc("plugins.md")
    user_flows = _doc("user-flows.md")

    assert "strips the `type` discriminator" not in api_errors
    assert "for example `/url`" not in api_errors
    assert "one discriminated `POST /v1/sources` body" not in plugins
    assert "old per-type add routes" not in plugins
    assert "takes one discriminated body" not in user_flows
    for text in (api_errors, plugins, user_flows):
        assert "`POST /v1/sources`" not in text


def test_source_docs_name_every_per_type_add_route_and_pointer_example() -> None:
    paths = json.loads((ROOT / "openapi.json").read_text(encoding="utf-8"))["paths"]
    for route in PER_TYPE_ADD_ROUTES:
        assert "post" in paths[route], route
    assert "put" in paths["/v1/sources/{source_id}/tags"]

    plugins = _doc("plugins.md")
    user_flows = _doc("user-flows.md")
    for route in PER_TYPE_ADD_ROUTES:
        assert f"`POST {route}`" in plugins, route
        assert f"`POST {route}`" in user_flows, route
    assert "`PUT /v1/sources/{source_id}/tags`" in plugins

    api_errors = _doc("api-errors.md")
    assert "`POST /v1/sources/feed`" in api_errors
    assert "`/url`" in api_errors


def test_source_docs_state_required_plugin_fields_and_retry_scope() -> None:
    """The source-add contract names every required field and the real transient-failure rule."""
    plugins = _doc("plugins.md")
    assert "`plugin_id`, `config` and `name`" in plugins
    assert "Substacks and recipes also accept optional `name`" in plugins
    assert "`POST /v1/sources/plugin` keeps it for later retry" in plugins


def test_a_source_route_openapi_does_not_mount_is_a_finding(check: Any, tmp_path: Path) -> None:
    """The false `POST /v1/sources` contract read as a working endpoint for weeks."""
    _write(tmp_path, "openapi.json", json.dumps({"paths": {"/v1/sources/feed": {"post": {}}}}))
    _route_doc(tmp_path, "follow with `POST /v1/sources/feed` or `POST /v1/sources`")
    (finding,) = check.scan(tmp_path)
    assert finding.cited == "POST /v1/sources", finding
    assert finding.problem == "no such OpenAPI route", finding
    assert finding.line == 3, finding


def test_a_source_route_placeholder_matches_the_mounted_shape(check: Any, tmp_path: Path) -> None:
    """Docs write `{id}` where OpenAPI writes `{source_id}`; one route, not two."""
    _write(
        tmp_path,
        "openapi.json",
        json.dumps({"paths": {"/v1/sources/{source_id}/tags": {"put": {}}}}),
    )
    _route_doc(tmp_path, "set channels with `PUT /v1/sources/{id}/tags`")
    assert check.scan(tmp_path) == []


def test_a_historical_archive_page_may_name_a_retired_route(check: Any, tmp_path: Path) -> None:
    """Archive and mockup pages are records; only live docs make a callable-route claim."""
    _write(tmp_path, "openapi.json", json.dumps({"paths": {}}))
    _write(tmp_path, "docs/archive/old.md", "# Old\n\n`POST /v1/sources`\n")
    assert check.scan(tmp_path) == []
