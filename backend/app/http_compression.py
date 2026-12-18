"""Gzip for the internal API answers (read-path-1, scout study §4.2).

The plan is 955 KB raw on the 60-item dev edition and crossed the internal hop with no
`content-encoding` (`grep GZipMiddleware` found none). Gzip at the default level costs
~5 ms on that body and cuts it ~10x; brotli is deliberately not used per request.

Starlette's `GZipMiddleware` matches the raw lowercase `gzip` substring of `Accept-Encoding`, so
`gzip;q=0, identity` would be compressed even though the client refused gzip, while `*` and
`GZIP` would be left identity even though the client accepted it. The outer
`_AcceptEncodingPreference` normalises the header once through the same RFC 9110 parser
(`app.http_caching.accepts_gzip`) the plan route uses: accepted becomes `gzip`, refused
becomes `identity`.
"""

from __future__ import annotations

from fastapi import FastAPI
from fastapi.middleware.gzip import GZipMiddleware
from starlette.datastructures import Headers
from starlette.types import ASGIApp, Receive, Scope, Send

from app.http_caching import accepts_gzip

MIN_GZIP_BYTES = 1024


class _AcceptEncodingPreference:
    """Normalise `Accept-Encoding` to `gzip` or `identity` for the stock gzip middleware."""

    def __init__(self, app: ASGIApp) -> None:
        self.app = app

    async def __call__(self, scope: Scope, receive: Receive, send: Send) -> None:
        if scope["type"] == "http":
            header = Headers(scope=scope).get("accept-encoding")
            if header is not None:
                coding = b"gzip" if accepts_gzip(header) else b"identity"
                headers = [
                    (name, value)
                    for name, value in scope["headers"]
                    if name.lower() != b"accept-encoding"
                ]
                headers.append((b"accept-encoding", coding))
                scope = {**scope, "headers": headers}
        await self.app(scope, receive, send)


def install_http_compression(app: FastAPI) -> None:
    """Compress JSON answers above the small-body threshold."""
    app.add_middleware(GZipMiddleware, minimum_size=MIN_GZIP_BYTES)
    app.add_middleware(_AcceptEncodingPreference)
