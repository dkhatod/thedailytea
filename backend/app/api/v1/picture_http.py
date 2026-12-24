"""The picture route's HTTP shapes: 404 errors, strong byte ETags and conditional reads."""

from __future__ import annotations

import hashlib

from fastapi import Response

from app.core.errors import AppError
from app.http_caching import if_none_match_matches


class PictureNotFound(AppError):
    """No such picture *for this reader*: the same 404 an unknown item gets (AGENTS.md)."""

    code = "not_found"
    http_status = 404


class CutoutNotFound(AppError):
    """No such cut-out *for this reader*: the same 404, and never a 403 (ADR-0125)."""

    code = "not_found"
    http_status = 404


def bytes_response(
    body: bytes,
    *,
    media_type: str,
    cache_control: str,
    if_none_match: str | None,
) -> Response:
    """The byte answer with a strong ETag and cache policy, or a bodiless 304."""
    etag = f'"{hashlib.sha256(body).hexdigest()}"'
    headers = {"ETag": etag, "Cache-Control": cache_control}
    if if_none_match_matches(if_none_match, etag):
        return Response(status_code=304, headers=headers)
    return Response(content=body, media_type=media_type, headers=headers)
