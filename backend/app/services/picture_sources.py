"""Where a drawn picture's bytes come from: a stored plate, or the source host.

Split from `pictures.py` so the serving module stays inside its size budget while the route keeps
importing the same names and tests keep patching `pictures._fetch`.
"""

from __future__ import annotations

MAX_FETCH_BYTES = 3 * 1024 * 1024


class PictureUnavailable(Exception):
    """The picture cannot be served: a refused destination, not an image, over the cap."""


def _derived(
    url: str,
    *,
    transform: str | None = None,
    artifact_digest: str | None = None,
    source_digest: str | None = None,
) -> bytes | None:
    """One derived plate, only when the request names its transform, artifact and source identity.

    An address alone never substitutes a stored crop or enlargement for the original: the caller
    must ask for one transform, name the plate's own digest, and hold the source content digest
    the encoder measured. Any missing or mismatched identity is a miss, never a guess.
    """
    from app.services.derived_pictures import TRANSFORMS, Store

    if not isinstance(url, str) or not url.strip():
        return None
    if not transform or transform not in TRANSFORMS:
        return None
    if not artifact_digest or not source_digest:
        return None
    try:
        plate = Store.at().record(source_digest, transform)
    except (OSError, ValueError):
        return None
    if plate is None or plate.artifact_digest != artifact_digest:
        return None
    return plate.body


async def _fetch(url: str) -> bytes:
    """The original bytes, through the fetch layer's guard: one client, one picture."""
    from app.fetch import BlockedDestinationError, ResponseTooLargeError, build_client

    try:
        async with build_client(max_bytes=MAX_FETCH_BYTES) as http:
            response = await http.get(url)
    except (BlockedDestinationError, ResponseTooLargeError) as error:
        raise PictureUnavailable(str(error)) from error
    except Exception as error:
        raise PictureUnavailable("the picture could not be fetched") from error
    if response.status_code >= 400:
        raise PictureUnavailable(f"the source answered {response.status_code}")
    if not response.headers.get("content-type", "").startswith("image/"):
        raise PictureUnavailable("the source did not answer an image")
    return response.content
