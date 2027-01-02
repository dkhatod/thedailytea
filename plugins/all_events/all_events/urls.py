"""AllEvents city URL detection (SDK-only)."""

from __future__ import annotations

import re
from urllib.parse import urlsplit

from thedailytea_sdk.sdk import UrlMatch

_CITY = re.compile(r"^[a-z0-9][a-z0-9-]*$")
_HOST = re.compile(r"^(?:www\.)?(?:[a-z0-9-]+\.)*allevents\.in$")


def _title(slug: str) -> str:
    return " ".join(part[:1].upper() + part[1:] for part in slug.split("-") if part)[:100]


def match_url(value: str) -> UrlMatch | None:
    """An allevents.in city address or city name as the plugin's city identity."""
    raw = value.strip()
    if not raw:
        return None
    lowered = raw.lower()
    if raw.startswith(("http://", "https://")) or lowered.startswith(
        ("allevents.in/", "www.allevents.in/")
    ):
        try:
            parts = urlsplit(raw if "://" in raw else f"https://{raw}")
        except ValueError:
            return None
        if not _HOST.match((parts.hostname or "").lower()):
            return None
        path = [segment for segment in parts.path.split("/") if segment]
        if not path or not _CITY.match(path[0].lower()):
            return None
        city = path[0].lower()
    else:
        if any(ch in raw for ch in "./:@?#\\"):
            return None
        city = re.sub(r"[^a-z0-9]+", "-", lowered.split(",")[0]).strip("-")
        if not city or not _CITY.match(city) or len(city) > 63:
            return None
    return UrlMatch(
        config={"city": city},
        source_name=_title(city),
        canonical_url=f"https://allevents.in/{city}",
    )
