"""Closed, complete account weather preference payload."""

from dataclasses import asdict
from typing import Literal
from uuid import UUID

from pydantic import BaseModel, ConfigDict, Field, field_validator, model_validator

from app.core.weather_prefs import WeatherLocation, WeatherPrefs


class WeatherLocationPayload(BaseModel):
    model_config = ConfigDict(extra="forbid")

    version: Literal[1]
    label: str = Field(min_length=1, max_length=200, strict=True)
    latitude: float = Field(ge=-90, le=90, strict=True, allow_inf_nan=False)
    longitude: float = Field(ge=-180, le=180, strict=True, allow_inf_nan=False)

    @field_validator("version", mode="before")
    @classmethod
    def strict_version(cls, value: object) -> object:
        if type(value) is not int:
            raise ValueError("version must be an integer")
        return value

    @field_validator("latitude", "longitude")
    @classmethod
    def round_coordinate(cls, value: float) -> float:
        return round(value, 2)


class WeatherPrefsPayload(BaseModel):
    model_config = ConfigDict(extra="forbid")

    location: WeatherLocationPayload | None
    unit: Literal["F", "C"]
    mode: Literal["manual", "device"] = Field(
        default="manual",
        description="Location source; omitted by older clients defaults to manual.",
    )

    @model_validator(mode="after")
    def validate_location_mode(self) -> "WeatherPrefsPayload":
        if self.location is None and self.mode != "manual":
            raise ValueError("mode must be manual when location is null")
        return self

    def to_prefs(self) -> WeatherPrefs:
        location = WeatherLocation(**self.location.model_dump()) if self.location else None
        return WeatherPrefs(location=location, unit=self.unit, mode=self.mode)

    @classmethod
    def from_prefs(cls, prefs: WeatherPrefs) -> "WeatherPrefsPayload":
        return cls(**asdict(prefs))


class WeatherPrefsResponse(BaseModel):
    user_id: UUID
    write_token: str
    saved: bool
    preferences: WeatherPrefsPayload
