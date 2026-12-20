"""Facts stated by an AllEvents listing card."""

from datetime import datetime

from app.curated.contracts.facts import When
from app.curated.facts.adapter_types import Draft, StoredVersion
from app.curated.facts.clean import prose
from app.curated.facts.pictures import lead_picture
from app.curated.facts.values import text

PLUGIN = "all_events"


def draft(version: StoredVersion) -> Draft:
    """A listing is an event; it does not state a body or runtime."""
    payload = version.payload
    raw_start = text(payload.get("starts_at"))
    zone = text(payload.get("timezone"))
    start = None
    if raw_start is not None:
        try:
            parsed = datetime.fromisoformat(raw_start)
            if parsed.tzinfo is not None and parsed.utcoffset() is not None:
                start = When(at=parsed, kind="starts", zone=zone)
        except ValueError:
            pass
    location = text(payload.get("location"))
    venue = text(payload.get("venue"))
    stated = venue or location
    place = text(prose(stated)) if stated else None
    return Draft(kind="event", when=start, place=place, picture=lead_picture(payload))
