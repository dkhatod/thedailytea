"""Shared values and text helpers for the concerts plugin."""

from __future__ import annotations

import re
from dataclasses import dataclass
from datetime import timedelta

PAST_GRACE = timedelta(hours=12)
MAX_LOCATIONS = 5


@dataclass(frozen=True)
class Location:
    """One reader-chosen place to search, without coordinates."""

    label: str | None = None
    city: str | None = None
    region: str | None = None
    country: str | None = None
    postal_code: str | None = None

    def tag(self) -> str:
        """The place label shown on events found here, or its composed fields."""
        if self.label:
            return self.label
        parts = [p for p in (self.city, self.region, self.country, self.postal_code) if p]
        return ", ".join(parts)

    def has_filter(self) -> bool:
        return any((self.city, self.region, self.country, self.postal_code))


def collapse(value: str) -> str:
    """One line of visible text with runs of whitespace collapsed."""
    return " ".join(value.split())


def text_field(value: object) -> str | None:
    """A stated non-empty string, whitespace-collapsed, or None."""
    if not isinstance(value, str):
        return None
    cleaned = collapse(value)
    return cleaned or None


def split_location(text: str) -> tuple[str | None, str | None]:
    """Venue and address from a stated separator; no separator, no address."""
    cleaned = collapse(text)
    if not cleaned:
        return None, None
    match = re.split(r"\s+(?:-|\u2013|\u2014|\||\u00b7)\s+|,", cleaned, maxsplit=1)
    if len(match) == 1:
        return cleaned, None
    venue = match[0].strip() or None
    address = match[1].strip() or None
    return venue, address


def fold_phrase(text: str) -> str:
    """The case-folded, whitespace-collapsed form used for whole-phrase matches."""
    return collapse(text).casefold()


def contains_phrase(title: str, phrase: str) -> bool:
    """Whether a title contains the phrase as whole words, case-insensitive."""
    folded = fold_phrase(title)
    if not phrase:
        return False
    return re.search(rf"(?<!\w){re.escape(phrase)}(?!\w)", folded) is not None
