"""Conditional JSON reads: a strong ETag from the body, and 304 when it matches.

Read-path-1 (scout study §4.2, §7.2c): every immutable edition read advertised an `ETag`
and then answered **200** with the whole body to `If-None-Match` — 955 KB of plan on the
dev paper for a representation the browser already had. RFC 9110 §13.1.2: a matching
validator answers 304 with no body, keeping the headers a cache needs.
"""

from __future__ import annotations

import hashlib
import json
from collections.abc import Mapping

from fastapi import Request
from fastapi.responses import JSONResponse, Response


def etag_for(body: Mapping[str, object]) -> str:
    """The strong validator of a JSON body: one hash over canonical keys."""
    digest = hashlib.sha256(json.dumps(body, sort_keys=True, default=str).encode()).hexdigest()
    return f'"{digest}"'


def if_none_match_matches(header: str | None, etag: str) -> bool:
    """Weak comparison over a comma list or `*` (RFC 9110 §13.1.2)."""
    if not header:
        return False
    for candidate in header.split(","):
        token = candidate.strip()
        if token == "*":
            return True
        if token.startswith("W/"):
            token = token[2:].strip()
        if token == etag:
            return True
    return False


async def etag_body(
    request: Request, body: Mapping[str, object], cache_control: str
) -> Response:
    """The JSON answer with `ETag`/`Cache-Control`/`Vary`, or a bodiless 304."""
    etag = etag_for(body)
    headers = {"ETag": etag, "Cache-Control": cache_control, "Vary": "Accept-Encoding"}
    if if_none_match_matches(request.headers.get("if-none-match"), etag):
        return Response(status_code=304, headers=headers)
    return JSONResponse(body, headers=headers)
