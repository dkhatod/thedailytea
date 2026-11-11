"""Account weather preferences, independent of weather observations."""

from dataclasses import dataclass
from typing import Literal


@dataclass(frozen=True)
class WeatherLocation:
    version: Literal[1]
    label: str
    latitude: float
    longitude: float


@dataclass(frozen=True)
class WeatherPrefs:
    location: WeatherLocation | None = None
    unit: Literal["F", "C"] = "F"
    mode: Literal["manual", "device"] = "manual"


DEFAULT_PREFS = WeatherPrefs()
