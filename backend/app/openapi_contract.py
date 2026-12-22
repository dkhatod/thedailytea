"""Contract-only OpenAPI additions for the typed API."""

from __future__ import annotations

from typing import Any

from fastapi import FastAPI

from app.schemas.problem import Problem

COOKIE_AUTH = "cookieAuth"
COOKIE_PARAMETER = "tdt_session"


def _problem_components() -> dict[str, Any]:
    problem = Problem.model_json_schema(ref_template="#/components/schemas/{model}")
    definitions: dict[str, Any] = problem.pop("$defs", {})
    problem["properties"]["errors"].pop("default", None)
    definitions["Problem"] = problem
    return definitions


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
        for path_item in schema.get("paths", {}).values():
            for operation in path_item.values():
                if not isinstance(operation, dict):
                    continue
                if any(COOKIE_AUTH in requirement for requirement in operation.get("security", [])):
                    operation["parameters"] = [
                        parameter
                        for parameter in operation.get("parameters", [])
                        if not (
                            parameter.get("in") == "cookie"
                            and parameter.get("name") == COOKIE_PARAMETER
                        )
                    ]
        return schema

    app.openapi = openapi
