"""The instance app's shape and the address rule (ADR-0128; no database).

The stored row and the environment are two homes for one object; what this file
proves is the object itself: when it offers Connect, where the provider returns
to, and that its secret cannot be printed by accident.
"""

from __future__ import annotations

import pytest
from pydantic import SecretStr

from app.config import Settings
from app.config_connections import origin_only
from app.core.connections import SPOTIFY
from app.core.source_secrets import decrypt_secrets, encrypt_secrets
from app.services.instance_app import InstanceApp, InvalidInstanceAppError, from_settings


def _env(*, client_id: str | None, secret: str | None, base: str | None) -> Settings:
    """Settings carrying only the three environment fields under test."""
    return Settings(
        database_url="postgresql://user:pass@dead.invalid/unused",
        secrets_key=SecretStr("k" * 32),
        spotify_client_id=client_id,
        spotify_client_secret=SecretStr(secret) if secret else None,
        public_base_url=base,
    )


def test_connect_is_offered_only_with_all_three_parts() -> None:
    full = InstanceApp("id", "secret", "http://127.0.0.1:5173")
    assert full.configured
    assert not InstanceApp("id", "secret", "").configured
    assert not InstanceApp("id", "", "http://127.0.0.1:5173").configured
    assert not InstanceApp("", "secret", "http://127.0.0.1:5173").configured


def test_redirect_uri_is_the_base_address_plus_the_callback() -> None:
    app = InstanceApp("id", "secret", "https://tea.example.com/")
    assert app.redirect_uri(SPOTIFY) == "https://tea.example.com/connect/spotify/callback"


def test_apps_are_empty_when_the_instance_is_not_set_up() -> None:
    assert InstanceApp().apps() == {}


def test_the_secret_never_prints() -> None:
    app = InstanceApp("id", "very-secret", "http://127.0.0.1:5173")
    assert "very-secret" not in repr(app)
    assert "very-secret" not in str(app.apps()[SPOTIFY])


def test_the_environment_is_read_as_one_object() -> None:
    app = from_settings(_env(client_id=" id ", secret=" secret ", base=" http://127.0.0.1:5173 "))
    assert app == InstanceApp("id", "secret", "http://127.0.0.1:5173")
    assert app.configured


def test_an_unset_environment_offers_nothing() -> None:
    assert not from_settings(_env(client_id=None, secret=None, base=None)).configured


@pytest.mark.parametrize(
    "value",
    [
        "http://127.0.0.1:5173",
        "https://tea.example.com",
        "http://127.0.0.1:5173/",
    ],
)
def test_the_base_url_accepts_an_origin(value: str) -> None:
    assert origin_only(value) in ("http://127.0.0.1:5173", "https://tea.example.com")


@pytest.mark.parametrize(
    "value",
    [
        "",
        "   ",
        "127.0.0.1:5173",
        "http://127.0.0.1:5173/path",
        "http://127.0.0.1:5173/?q=1",
        "ftp://127.0.0.1",
    ],
)
def test_the_base_url_refuses_anything_but_an_origin(value: str) -> None:
    if not value.strip():
        assert origin_only(value) is None
        return
    with pytest.raises(ValueError):
        origin_only(value)


def test_a_stored_object_round_trips_through_the_source_secret_helper() -> None:
    """The key derivation is shared with source secrets: one Fernet, one rule."""
    import json

    values = {"client_id": "id", "client_secret": "s3cret", "public_base_url": "http://h:1"}
    token = encrypt_secrets(values, key="k" * 40)
    assert token is not None
    assert b"s3cret" not in token
    assert decrypt_secrets(token, key="k" * 40) == values
    assert json.loads(json.dumps(values))["client_id"] == "id"


def test_an_invalid_base_url_is_a_typed_error() -> None:
    with pytest.raises(InvalidInstanceAppError):
        # `save` validates before it writes; the check is the same function the
        # environment validator uses, so both homes refuse the same addresses.
        from app.services.instance_app import _checked_base_url

        _checked_base_url("http://127.0.0.1:5173/path")
