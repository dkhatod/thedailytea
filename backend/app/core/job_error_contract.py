"""The typed Job.error contract shared by storage, services and the API."""

from __future__ import annotations

import json
from collections.abc import Mapping

from app.core.errors import JOB_ERROR_CATEGORIES, JobError
from app.platform.errors.registry import REGISTRY
from app.platform.errors.spec import RETRYABLE

RETRYABLE_CATEGORIES = frozenset(
    category.value for category, retryable in RETRYABLE.items() if retryable
)
_CATEGORIES = frozenset(JOB_ERROR_CATEGORIES)
_CODE_CATEGORY: dict[str, str] = {
    "compose_failed": "internal",
    "edition_page_limit": "validation",
    "curated-failed": "validation",
    "bad_payload": "validation",
    "stale_publish": "conflict",
    "stale_running": "dependency",
    "attempts_exhausted": "dependency",
    "deadline_exceeded": "dependency",
    "cancelled": "cancelled",
}
_FALLBACK_CODE = "compose_failed"
_REASON_KEYS = frozenset({"kind", "code", "params"})
_MAX_REASON_BYTES = 4096


def sanitize_reason(raw: object) -> dict[str, object] | None:
    if not isinstance(raw, Mapping) or set(raw) != _REASON_KEYS:
        return None
    kind, code, params = raw.get("kind"), raw.get("code"), raw.get("params")
    if not isinstance(kind, str) or not kind or not isinstance(code, str) or not code:
        return None
    if not isinstance(params, Mapping):
        return None
    try:
        dumped = json.dumps(dict(params), sort_keys=True, separators=(",", ":"), allow_nan=False)
    except (TypeError, ValueError):
        return None
    if len(dumped.encode("utf-8")) > _MAX_REASON_BYTES:
        return None
    return {"kind": kind, "code": code, "params": dict(params)}


def job_error(code: str | None, *, reason: object = None) -> JobError:
    resolved: str | None = code if isinstance(code, str) and code else None
    if resolved in _CODE_CATEGORY:
        category = _CODE_CATEGORY[resolved]
    elif resolved is not None and (spec := REGISTRY.get(resolved)) is not None:
        category = spec.category.value
    else:
        resolved, category = _FALLBACK_CODE, _CODE_CATEGORY[_FALLBACK_CODE]
    if category not in _CATEGORIES:
        resolved, category = _FALLBACK_CODE, _CODE_CATEGORY[_FALLBACK_CODE]
    payload: JobError = {
        "code": resolved,
        "category": category,
        "retryable": category in RETRYABLE_CATEGORIES,
    }
    clean = sanitize_reason(reason)
    if clean is not None:
        payload["reason"] = clean
    return payload


def normalize_job_error(value: object) -> JobError | None:
    if value is None:
        return None
    if isinstance(value, str):
        return job_error(value)
    if not isinstance(value, Mapping):
        return None
    code = value.get("code")
    return job_error(code if isinstance(code, str) else None, reason=value.get("reason"))


def error_payload(error: str | Mapping[str, object] | None) -> dict[str, object] | None:
    if error is None:
        return None
    if isinstance(error, str):
        return dict(job_error(error))
    normalized = normalize_job_error(error)
    return dict(normalized) if normalized is not None else None


def error_json(
    error: str | Mapping[str, object] | None,
    *,
    reason: Mapping[str, object] | None = None,
) -> str | None:
    payload = error_payload(error)
    if payload is not None and reason is not None:
        clean = sanitize_reason(reason)
        if clean is not None:
            payload = {**payload, "reason": clean}
    return json.dumps(payload) if payload is not None else None
