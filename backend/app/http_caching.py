"""Conditional JSON reads: a weak ETag from the body, and 304 when it matches.

Read-path-1 (scout study §4.2, §7.2c): every immutable edition read advertised an `ETag`
and then answered **200** with the whole body to `If-None-Match` — 955 KB of plan on the
dev paper for a representation the browser already had. RFC 9110 §13.1.2: a matching
validator answers 304 with no body, keeping the headers a cache needs.

The validator is **weak** (`W/"…"`): `GZipMiddleware` sends the same JSON gzipped or as
identity, and a strong validator must name the exact bytes sent (RFC 9110 §8.8.3.3). One
weak tag is shared by both content-codings, and `If-None-Match` compares weakly, so the
tag the client stored answers 304 whichever encoding it kept.

`accepts_gzip` owns the Accept-Encoding test for both the plan route and the gzip
middleware, with RFC 9110 explicit-vs-wildcard precedence.
"""

from __future__ import annotations

import hashlib
import json
import re
from collections.abc import Mapping

from fastapi import Request
from fastapi.responses import JSONResponse, Response


def etag_for(body: Mapping[str, object]) -> str:
    """The weak validator of a JSON body: one hash over canonical keys, shared by codings."""
    digest = hashlib.sha256(json.dumps(body, sort_keys=True, default=str).encode()).hexdigest()
    return f'W/"{digest}"'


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


def if_none_match_matches(header: str | None, etag: str) -> bool:
    """Weak comparison over a comma list or `*` (RFC 9110 §13.1.2).

    Both sides drop a `W/` prefix: a stored strong `"x"` still matches `W/"x"`.
    """
    if not header:
        return False
    base = etag[2:].strip() if etag.startswith("W/") else etag
    for candidate in header.split(","):
        tag = candidate.strip()
        if tag == "*":
            return True
        if tag.startswith("W/"):
            tag = tag[2:].strip()
        if tag == base:
            return True
    return False


_Q_VALUE = re.compile(r"(?:0(?:\.[0-9]{0,3})?|1(?:\.0{0,3})?)")


def _q_value(params: list[str]) -> float:
    """The q-value of one Accept-Encoding entry: 1 without `q=`, 0 when malformed.

    Only RFC 9110 qvalue decimals are honoured: `0[.ddd]` or `1[.000]`.
    """
    raw = next((part[2:].strip() for part in params if part.startswith("q=")), None)
    if raw is None:
        return 1.0
    if not _Q_VALUE.fullmatch(raw):
        return 0.0
    return float(raw)


def accepts_gzip(header: str | None) -> bool:
    """Whether `Accept-Encoding` allows gzip, with RFC 9110 explicit-vs-wildcard precedence.

    An explicit `gzip` entry wins over `*`: `gzip;q=0, identity` and `gzip;q=0, *` are
    identity (an explicit refusal beats the wildcard), `gzip;q=0.5` and `*` are gzip, and
    an absent header, `identity` or `br` is identity. Shared by the plan route and the
    gzip middleware so one header negotiates one representation.
    """
    if not header:
        return False
    explicit: float | None = None
    wildcard: float | None = None
    for raw in header.split(","):
        parts = raw.lower().split(";")
        coding = parts[0].strip()
        if coding not in ("gzip", "*"):
            continue
        q = _q_value([part.strip() for part in parts[1:]])
        if coding == "gzip":
            explicit = q
        else:
            wildcard = q
    if explicit is not None:
        return explicit > 0
    if wildcard is not None:
        return wildcard > 0
    return False


async def etag_body(request: Request, body: Mapping[str, object], cache_control: str) -> Response:
    """The JSON answer with weak `ETag`/`Cache-Control`/`Vary`, or a bodiless 304."""
    etag = etag_for(body)
    headers = {"ETag": etag, "Cache-Control": cache_control, "Vary": "Accept-Encoding"}
    if if_none_match_matches(request.headers.get("if-none-match"), etag):
        return Response(status_code=304, headers=headers)
    return JSONResponse(body, headers=headers)
