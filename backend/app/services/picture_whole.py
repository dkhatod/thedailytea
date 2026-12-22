"""The whole-file fetch a decode reads through: `_whole_from` (ADR-0127, ADR-0136).

Split from `picture_sizes.py` when the guarded client's cap refusal moved next to the fetch
that raises it; `picture_sizes` re-exports the name so every caller keeps its path.
"""

from __future__ import annotations

from typing import TYPE_CHECKING

import httpx2 as httpx

if TYPE_CHECKING:
    from app.services.picture_sizes import Decoded, DecodeFetch


def _whole_from(http: httpx.AsyncClient) -> DecodeFetch:
    """A whole-file fetch over the run's client, for a decode. Failure is empty, never a raise.

    The body is read in chunks and abandoned past `MAX_DECODE_BYTES`, so a 12 MB original
    costs the first 8 MB and then answers `refused` instead of filling the run's memory —
    or, worse, growing a `missing` fact out of a cost decision.
    """

    async def fetch(url: str) -> Decoded:
        from app.fetch import ResponseTooLargeError
        from app.services.picture_sizes import MAX_DECODE_BYTES, Decoded

        try:
            async with http.stream("GET", url, headers={"Accept": "image/*"}) as response:
                if response.status_code >= 400:
                    return Decoded(empty=True)
                stated = response.headers.get("content-length", "")
                if stated.isdigit() and int(stated) > MAX_DECODE_BYTES:
                    return Decoded(refused=True)
                chunks = bytearray()
                async for chunk in response.aiter_bytes():
                    chunks += chunk
                    if len(chunks) > MAX_DECODE_BYTES:
                        return Decoded(refused=True)
                return Decoded(body=bytes(chunks))
        except ResponseTooLargeError:
            # why: a guarded client cap is a cost decision, never a transport failure · ADR-0127
            return Decoded(refused=True)
        except (httpx.HTTPError, TimeoutError):
            return Decoded()

    return fetch
