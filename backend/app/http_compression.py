"""Gzip for the internal API answers (read-path-1, scout study §4.2).

The plan is 955 KB raw on the 60-item dev edition and crossed the internal hop with no
`content-encoding` (`grep GZipMiddleware` found none). Gzip at the default level costs
~5 ms on that body and cuts it ~10x; brotli is deliberately not used per request.

Two exceptions belong to the same rule: a sent representation is never coded differently
from the tags that name it. The precompressed `/plan/wire` route chooses its own coding
and strong ETag per request (`encoding=gzip|identity`), so middleware must not gzip its
identity branch; and Starlette's responder appends `Vary: Accept-Encoding` to a value the
route already set, so one `Vary` token is emitted.
"""

from __future__ import annotations

from fastapi import FastAPI
from fastapi.middleware.gzip import GZipMiddleware
from starlette.types import Message, Receive, Scope, Send

MIN_GZIP_BYTES = 1024

#: The precompressed wire route owns its representation and its strong per-coding ETag.
WIRE_PATH_SUFFIX = "/plan/wire"


def _one_vary(headers: list[tuple[bytes, bytes]]) -> list[tuple[bytes, bytes]]:
    """Collapse duplicate `Vary` tokens into one header, preserving order and case."""
    vary_name: bytes | None = None
    tokens: list[str] = []
    rest: list[tuple[bytes, bytes]] = []
    for name, value in headers:
        if name.lower() != b"vary":
            rest.append((name, value))
            continue
        vary_name = vary_name or name
        for token in value.decode("latin-1").split(","):
            token = token.strip()
            if token and token.lower() not in (existing.lower() for existing in tokens):
                tokens.append(token)
    if vary_name is not None and tokens:
        rest.append((vary_name, ", ".join(tokens).encode("latin-1")))
    return rest


def _single_vary(send: Send) -> Send:
    async def deduped(message: Message) -> None:
        if message["type"] == "http.response.start":
            message["headers"] = _one_vary(message["headers"])
        await send(message)

    return deduped


class ApiGZipMiddleware(GZipMiddleware):
    """GZip JSON answers above the threshold, leaving the plan wire and one `Vary`."""

    async def __call__(self, scope: Scope, receive: Receive, send: Send) -> None:
        if scope["type"] != "http" or str(scope.get("path", "")).endswith(WIRE_PATH_SUFFIX):
            await self.app(scope, receive, send)
            return
        await super().__call__(scope, receive, _single_vary(send))


def install_http_compression(app: FastAPI) -> None:
    """Compress JSON answers above the small-body threshold."""
    app.add_middleware(ApiGZipMiddleware, minimum_size=MIN_GZIP_BYTES)
