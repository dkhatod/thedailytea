"""Account appearance preference, independent of weather."""

from dataclasses import dataclass
from typing import Literal

TimePreference = Literal["auto", "day", "night"]


@dataclass(frozen=True)
class AppearancePrefs:
    time_preference: TimePreference = "auto"


DEFAULT_PREFS = AppearancePrefs()
