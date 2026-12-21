"""Where a drawn picture's bytes come from: a stored plate, or the source host.

Split from `pictures.py` so the serving module stays inside its size budget while the route keeps
importing the same names and tests keep patching `pictures._fetch`.
"""

from __future__ import annotations

MAX_FETCH_BYTES = 3 * 1024 * 1024


class PictureUnavailable(Exception):
    """The picture cannot be served: a refused destination, not an image, over the cap."""


def _derived(url: str) -> bytes | None:
    """The stored derived plate for this address, when one exists: the bytes the page wants."""
    from app.services.derived_pictures import TRANSFORMS, Store

    store = Store.at()
    for transform in TRANSFORMS:
        found = store.read(url, transform)
        if found is not None:
            return found
    return None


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
