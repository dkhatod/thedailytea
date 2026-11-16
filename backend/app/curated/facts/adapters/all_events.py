"""Facts stated by an AllEvents listing card."""

from datetime import datetime

from app.curated.contracts.facts import When
from app.curated.facts.clean import prose
from app.curated.facts.types import Draft, StoredVersion
from app.curated.facts.values import text

PLUGIN = "all_events"


def draft(version: StoredVersion) -> Draft:
    """A listing is an event; it does not state a body or runtime."""
    raw_start = text(version.payload.get("starts_at"))
    start = None
    if raw_start is not None:
        try:
            parsed = datetime.fromisoformat(raw_start)
            if parsed.tzinfo is not None and parsed.utcoffset() is not None:
                start = When(at=parsed, kind="starts")
        except ValueError:
            pass
    location = text(version.payload.get("location"))
    place = text(prose(location)) if location else None
    return Draft(kind="event", when=start, place=place)
