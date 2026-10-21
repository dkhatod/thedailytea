"""RSS per-source extraction settings: which parts of an article to keep.

Pure functions: no database, no network, no plugin import (the plugin boundary
runs the other way — `plugins/rss` reads these defaults' *values*, never this
module, to stay import-linter clean). Two settings, both booleans, both
optional on a request:

- `full_text`: pull the full article body, or a summary only.
- `include_images`: keep images found in the body (and the lead image).

Both default to today's behavior, so a source with neither key set — every
source that existed before this story — is unaffected (docs/adr/0013).
"""

from __future__ import annotations

DEFAULT_FULL_TEXT = True
DEFAULT_INCLUDE_IMAGES = True


def extraction_patch(*, full_text: bool | None, include_images: bool | None) -> dict[str, bool]:
    """Only the fields actually provided, ready to merge into a source's config.

    Both omitted (`None`) is a harmless no-op: the caller still succeeds, it
    just changes nothing. There is nothing else to validate — both fields are
    plain booleans, and the API's request model already rejects anything else.
    """
    patch: dict[str, bool] = {}
    if full_text is not None:
        patch["full_text"] = full_text
    if include_images is not None:
        patch["include_images"] = include_images
    return patch
