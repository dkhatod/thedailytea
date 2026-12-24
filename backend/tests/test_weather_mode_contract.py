"""Database-free weather mode contract checks."""

import pytest
from pydantic import ValidationError

from app.config import Settings
from app.export_openapi import DEAD_URL
from app.main import create_app
from app.schemas.weather_prefs import WeatherPrefsPayload

LOCATION = {"version": 1, "label": "Town", "latitude": 37.22957, "longitude": -80.41394}


def test_manual_and_device_modes_round_trip() -> None:
    manual = WeatherPrefsPayload.model_validate(
        {"location": LOCATION, "unit": "C", "mode": "manual"}
    )
    assert manual.location is not None
    assert manual.location.latitude == 37.23
    device = WeatherPrefsPayload.model_validate(
        {"location": LOCATION, "unit": "C", "mode": "device"}
    )
    assert WeatherPrefsPayload.from_prefs(device.to_prefs()) == device


def test_missing_mode_is_rejected() -> None:
    with pytest.raises(ValidationError):
        WeatherPrefsPayload.model_validate({"location": LOCATION, "unit": "C"})


@pytest.mark.parametrize("mode", ["device", "other", None])
def test_null_location_rejects_invalid_mode(mode: object) -> None:
    with pytest.raises(ValidationError):
        WeatherPrefsPayload.model_validate({"location": None, "unit": "F", "mode": mode})


def test_openapi_requires_weather_session_token() -> None:
    spec = create_app(Settings(database_url=DEAD_URL, secrets_key="k" * 32)).openapi()
    put = spec["paths"]["/v1/me/weather"]["put"]
    token = next(p for p in put["parameters"] if p["name"] == "X-Weather-Token")
    assert token["in"] == "header"
    assert token["required"] is True
    assert "409" in put["responses"]
    response = spec["components"]["schemas"]["WeatherPrefsResponse"]
    assert {"user_id", "write_token", "saved", "preferences"} <= set(response["required"])
