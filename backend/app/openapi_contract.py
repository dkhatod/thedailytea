"""Contract-only OpenAPI additions for the typed API."""

from __future__ import annotations

from typing import Any

from fastapi import FastAPI

from app.platform.errors import PROBLEM_JSON
from app.schemas.problem import Problem

COOKIE_AUTH = "cookieAuth"
COOKIE_PARAMETER = "tdt_session"
_METHODS = ("get", "put", "post", "delete", "options", "head", "patch", "trace")
_PROBLEM_REF = {"$ref": "#/components/schemas/Problem"}
_CACHE_HEADER = {
    "description": "Errors are private and must not be cached",
    "schema": {"type": "string"},
}
_CHALLENGE_HEADER = {
    "description": "Authentication challenge",
    "schema": {"type": "string"},
}
_REQUEST_ID_HEADER = {
    "description": "Request correlation id equal to the Problem request_id",
    "schema": {"type": "string"},
}
_HEALTH_PATHS = frozenset({"/healthz", "/readyz"})


def _problem_components() -> dict[str, Any]:
    schema = Problem.model_json_schema(ref_template="#/components/schemas/{model}")
    definitions: dict[str, Any] = schema.pop("$defs", {})
    for name in ("errors", "errors_truncated"):
        schema.get("properties", {}).get(name, {}).pop("default", None)
    definitions["Problem"] = schema
    return definitions


def _problem_content(description: str | None = None) -> dict[str, Any]:
    content: dict[str, Any] = {"content": {PROBLEM_JSON: {"schema": _PROBLEM_REF}}}
    if description is not None:
        content["description"] = description
    return content


def _normalize_operation(operation: dict[str, Any]) -> None:
    if any(COOKIE_AUTH in requirement for requirement in operation.get("security", [])):
        operation["parameters"] = [
            parameter
            for parameter in operation.get("parameters", [])
            if not (parameter.get("in") == "cookie" and parameter.get("name") == COOKIE_PARAMETER)
        ]
    responses = operation.setdefault("responses", {})
    for status, response in list(responses.items()):
        if not isinstance(response, dict):
            continue
        if not (
            status == "422"
            or (status.isdigit() and (status.startswith("4") or status.startswith("5")))
        ):
            continue
        response.update(_problem_content(response.get("description")))
        headers = response.setdefault("headers", {})
        headers.setdefault("Cache-Control", _CACHE_HEADER)
        headers.setdefault("X-Request-ID", _REQUEST_ID_HEADER)
        if status == "401":
            headers.setdefault("WWW-Authenticate", _CHALLENGE_HEADER)
    default = responses.get("default")
    if not isinstance(default, dict):
        default = {}
    default.update(_problem_content(default.get("description", "Unexpected error")))
    default_headers = default.setdefault("headers", {})
    default_headers.setdefault("Cache-Control", _CACHE_HEADER)
    default_headers.setdefault("X-Request-ID", _REQUEST_ID_HEADER)
    responses["default"] = default


def install_openapi_contract(app: FastAPI) -> None:
    generate = app.openapi

    def openapi() -> dict[str, Any]:
        schema = generate()
        components = schema.setdefault("components", {})
        components.setdefault("securitySchemes", {})[COOKIE_AUTH] = {
            "type": "apiKey",
            "in": "cookie",
            "name": COOKIE_PARAMETER,
        }
        schemas = components.setdefault("schemas", {})
        for name, definition in _problem_components().items():
            schemas.setdefault(name, definition)
        for path, path_item in schema.get("paths", {}).items():
            if path in _HEALTH_PATHS or not isinstance(path_item, dict):
                continue
            for method in _METHODS:
                operation = path_item.get(method)
                if isinstance(operation, dict):
                    _normalize_operation(operation)
        for obsolete in ("HTTPValidationError", "ValidationError"):
            schemas.pop(obsolete, None)
        return schema

    app.openapi = openapi
