"""Database-free weather mode and clean-v1 precondition checks."""

import pytest
from pydantic import ValidationError

from app.config import Settings
from app.export_openapi import DEAD_URL
from app.main import create_app
from app.schemas.weather_prefs import WeatherPrefsPayload

LOCATION = {"version": 1, "label": "Town", "latitude": 37.22957, "longitude": -80.41394}
URL = "/v1/account/weather"


def test_legacy_and_device_modes_round_trip() -> None:
    legacy = WeatherPrefsPayload.model_validate({"location": LOCATION, "unit": "C"})
    assert legacy.mode == "manual"
    assert legacy.location is not None
    assert legacy.location.latitude == 37.23
    device = WeatherPrefsPayload.model_validate(
        {"location": LOCATION, "unit": "C", "mode": "device"}
    )
    assert WeatherPrefsPayload.from_prefs(device.to_prefs()) == device


@pytest.mark.parametrize("mode", ["device", "other", None])
def test_null_location_rejects_invalid_mode(mode: object) -> None:
    with pytest.raises(ValidationError):
        WeatherPrefsPayload.model_validate({"location": None, "unit": "F", "mode": mode})


def test_openapi_requires_etag_preconditions_without_session_token() -> None:
    spec = create_app(Settings(database_url=DEAD_URL, secrets_key="k" * 32)).openapi()
    assert set(spec["paths"][URL]) == {"get", "put"}
    put = spec["paths"][URL]["put"]
    headers = {p["name"].lower(): p for p in put["parameters"] if p["in"] == "header"}
    assert {"if-match", "if-none-match"} <= set(headers)
    assert not [p for p in put["parameters"] if p["name"] == "X-Weather-Token"]
    assert {"403", "412"} <= set(put["responses"])
    assert set(put["responses"]["412"]["content"]) == {"application/problem+json"}
    response = spec["components"]["schemas"]["WeatherPrefsResponse"]
    assert "write_token" not in response["properties"]
    assert {"user_id", "saved", "preferences"} <= set(response["required"])
