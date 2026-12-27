"""Facts stated by a keyless music release item."""

from app.curated.facts.adapter_types import Draft, StoredVersion
from app.curated.facts.values import text

PLUGIN = "music_releases"


def draft(version: StoredVersion) -> Draft:
    payload = version.payload
    artist = text(payload.get("artist"))
    primary = text(payload.get("primary_type"))
    raw_secondary = payload.get("secondary_types")
    secondary = (
        [value.strip() for value in raw_secondary if isinstance(value, str) and value.strip()]
        if isinstance(raw_secondary, list)
        else []
    )
    released = text(payload.get("first_release_date")) or text(payload.get("release_date"))
    parts = ([primary] if primary else []) + secondary + ([released] if released else [])
    return Draft(kind="article", shape="listing", summary=" · ".join(parts), creator=artist)
