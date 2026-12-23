"""RFC 6901 pointers and bounded field-error normalization."""

from __future__ import annotations

from collections.abc import Iterable, Sequence
from typing import Any

MAX_FIELD_ERRORS = 50
_OTHER_SOURCES = frozenset({"query", "path", "header", "cookie"})
_SECTIONS = {"invalid_config": "config", "invalid_recipe": "recipe"}


def encode_pointer(tokens: Iterable[object]) -> str:
    parts: list[str] = []
    for token in tokens:
        text = str(token).replace("~", "~0").replace("/", "~1")
        parts.append("/" + text)
    return "".join(parts)


def _cap(errors: list[dict[str, Any]]) -> tuple[list[dict[str, Any]], bool]:
    if len(errors) > MAX_FIELD_ERRORS:
        return errors[:MAX_FIELD_ERRORS], True
    return errors, False


def _pointer_for(error_code: str, field_error: dict[str, Any], request_path: str) -> str | None:
    if "pointer" in field_error:
        pointer = field_error["pointer"]
        return pointer if isinstance(pointer, str) else None
    field = str(field_error.get("field", ""))
    tokens = field.split(".") if field else []
    section = field_error.get("section")
    if isinstance(section, str) and section:
        return encode_pointer([section, *tokens])
    if error_code in _SECTIONS:
        return encode_pointer([_SECTIONS[error_code], *tokens])
    if error_code == "invalid_settings":
        error_kind = str(field_error.get("code", ""))
        chosen = "secrets" if error_kind == "not_a_secret" else "config"
        return encode_pointer([chosen, *tokens])
    return None


def normalize_validation_errors(errors: Sequence[Any]) -> tuple[list[dict[str, Any]], bool]:
    normalized: list[dict[str, Any]] = []
    for error in errors:
        loc = list(error.get("loc") or ())
        source = str(loc[0]) if loc else ""
        path = loc[1:] if source in ("body", "query", "path", "header", "cookie") else loc
        field = ".".join(str(part) for part in path)
        pointer = None if source in _OTHER_SOURCES else encode_pointer(path)
        normalized.append(
            {
                "field": field,
                "code": str(error.get("type", "validation_error")),
                "pointer": pointer,
            }
        )
    return _cap(normalized)


def normalize_app_errors(
    code: str, errors: Sequence[Any], *, request_path: str = ""
) -> tuple[list[dict[str, Any]], bool]:
    normalized: list[dict[str, Any]] = []
    for error in errors:
        if not isinstance(error, dict):
            continue
        field = str(error.get("field", ""))
        normalized.append(
            {
                "field": field,
                "code": str(error.get("code", "invalid")),
                "pointer": _pointer_for(code, error, request_path),
            }
        )
    return _cap(normalized)
