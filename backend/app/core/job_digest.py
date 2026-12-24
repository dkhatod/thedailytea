"""Canonical request digest and Idempotency-Key validation for job commands."""

from __future__ import annotations

import hashlib
import json
import uuid

IDEMPOTENCY_KEY_MAX = 128


def valid_idempotency_key(key: object) -> bool:
    """A 1..128 character visible ASCII token: never echoed, never logged."""
    if not isinstance(key, str) or not 1 <= len(key) <= IDEMPOTENCY_KEY_MAX:
        return False
    return all(0x21 <= ord(char) <= 0x7E for char in key)


def canonical_request(
    *,
    method: str,
    path: str,
    resource_id: uuid.UUID,
    verb: str,
    body: dict[str, object] | None = None,
) -> dict[str, object]:
    return {
        "method": method,
        "path": path,
        "resource_id": str(resource_id),
        "verb": verb,
        "body": dict(body) if body is not None else {},
    }


def request_digest(
    *,
    method: str,
    path: str,
    resource_id: uuid.UUID,
    verb: str,
    body: dict[str, object] | None = None,
) -> str:
    canonical = canonical_request(
        method=method, path=path, resource_id=resource_id, verb=verb, body=body
    )
    encoded = json.dumps(
        canonical, sort_keys=True, separators=(",", ":"), ensure_ascii=False, allow_nan=False
    )
    return hashlib.sha256(encoded.encode("utf-8")).hexdigest()


def compose_digest(resource_id: uuid.UUID) -> str:
    return request_digest(
        method="POST",
        path=f"/v1/profiles/{resource_id}/editions",
        resource_id=resource_id,
        verb="compose",
        body={},
    )
