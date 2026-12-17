"""Gzip for the internal API answers (read-path-1, scout study §4.2).

The plan is 955 KB raw on the 60-item dev edition and crossed the internal hop with no
`content-encoding` (`grep GZipMiddleware` found none). Gzip at the default level costs
~5 ms on that body and cuts it ~10x; brotli is deliberately not used per request.
"""

from __future__ import annotations

from fastapi import FastAPI
from fastapi.middleware.gzip import GZipMiddleware

MIN_GZIP_BYTES = 1024


def install_http_compression(app: FastAPI) -> None:
    """Compress JSON answers above the small-body threshold."""
    app.add_middleware(GZipMiddleware, minimum_size=MIN_GZIP_BYTES)
