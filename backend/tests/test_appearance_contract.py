"""Appearance schema and OpenAPI contract without a database."""

import pytest
from pydantic import ValidationError

from app.config import Settings
from app.core.appearance_prefs import DEFAULT_PREFS
from app.export_openapi import DEAD_URL
from app.main import create_app
from app.schemas.appearance_prefs import AppearancePrefsPayload

URL = "/v1/account/appearance"


def test_default_and_payload_validation() -> None:
    assert DEFAULT_PREFS.time_preference == "auto"
    for value in ("auto", "day", "night"):
        assert AppearancePrefsPayload(time_preference=value).to_prefs().time_preference == value
    for payload in ({}, {"time_preference": "dark"}, {"time_preference": "day", "extra": 1}):
        with pytest.raises(ValidationError):
            AppearancePrefsPayload.model_validate(payload)


def test_openapi_exposes_appearance_contract() -> None:
    app = create_app(Settings(database_url=DEAD_URL, secrets_key="k" * 32))
    spec = app.openapi()
    assert set(spec["paths"][URL]) == {"get", "put"}
    put = spec["paths"][URL]["put"]
    headers = {p["name"].lower(): p for p in put["parameters"] if p["in"] == "header"}
    assert {"if-match", "if-none-match"} <= set(headers)
    assert headers["if-match"]["required"] is False
    assert headers["if-none-match"]["required"] is False
    assert "412" in put["responses"]
    assert "403" in put["responses"]
    assert set(put["responses"]["412"]["content"]) == {"application/problem+json"}
    payload = spec["components"]["schemas"]["AppearancePrefsPayload"]
    assert payload["required"] == ["time_preference"]
    assert payload["properties"]["time_preference"]["enum"] == ["auto", "day", "night"]
    assert payload["additionalProperties"] is False
    response = spec["components"]["schemas"]["AppearancePrefsResponse"]
    assert "write_token" not in response["properties"]
    assert {"user_id", "saved", "preferences"} <= set(response["required"])
    assert response["properties"]["user_id"]["format"] == "uuid"
