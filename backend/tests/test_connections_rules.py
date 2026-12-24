"""Connected accounts: the pure rules and the settings that switch them on (ADR-0118)."""

from __future__ import annotations

import base64
import hashlib
from urllib.parse import parse_qs, urlsplit

import pytest
from pydantic import SecretStr

from app.config import Settings
from app.core.connections import (
    DEFAULT_RETURN_TO,
    SPOTIFY_SCOPES,
    ProviderApp,
    UnknownProviderError,
    ensure_provider,
    hash_state,
    new_pkce,
    new_state,
    safe_return_to,
    spotify_authorize_url,
)
from app.services.instance_app import from_settings
from tests.support import DEAD_URL, app_settings


def test_the_authorize_url_asks_for_read_only_access_with_state_and_pkce() -> None:
    url = spotify_authorize_url(
        client_id="the-client",
        redirect_uri="http://127.0.0.1:5173/connect/spotify/callback",
        state="s1",
        challenge="c1",
    )
    parts = urlsplit(url)
    assert (parts.scheme, parts.netloc, parts.path) == (
        "https",
        "accounts.spotify.com",
        "/authorize",
    )
    query = {k: v[0] for k, v in parse_qs(parts.query).items()}
    assert query["response_type"] == "code"
    assert query["client_id"] == "the-client"
    assert query["redirect_uri"] == "http://127.0.0.1:5173/connect/spotify/callback"
    assert (query["state"], query["code_challenge"], query["code_challenge_method"]) == (
        "s1",
        "c1",
        "S256",
    )
    assert query["scope"].split() == list(SPOTIFY_SCOPES)


def test_the_scopes_are_read_only() -> None:
    assert SPOTIFY_SCOPES == ("user-follow-read", "user-library-read")
    assert not any("modify" in scope or "write" in scope for scope in SPOTIFY_SCOPES)


def test_a_pkce_challenge_is_the_s256_of_its_verifier() -> None:
    pkce = new_pkce()
    digest = hashlib.sha256(pkce.verifier.encode()).digest()
    assert pkce.challenge == base64.urlsafe_b64encode(digest).rstrip(b"=").decode()
    assert 43 <= len(pkce.verifier) <= 128  # RFC 7636
    assert new_pkce().verifier != pkce.verifier


def test_states_are_unguessable_and_stored_only_as_a_hash() -> None:
    first, second = new_state(), new_state()
    assert first != second
    assert len(first) >= 32
    assert hash_state(first) != first
    assert hash_state(first) == hash_state(first)
    assert hash_state(first) != hash_state(second)


@pytest.mark.parametrize(
    ("given", "expected"),
    [
        (None, DEFAULT_RETURN_TO),
        ("", DEFAULT_RETURN_TO),
        ("/sources", "/sources"),
        ("/sources?settings=abc", "/sources?settings=abc"),
        ("/onboarding", "/onboarding"),
        ("https://evil.example/steal", DEFAULT_RETURN_TO),
        ("//evil.example", DEFAULT_RETURN_TO),
        ("/\\evil.example", DEFAULT_RETURN_TO),
        ("sources", DEFAULT_RETURN_TO),
        ("/ok\nSet-Cookie: x=1", DEFAULT_RETURN_TO),
    ],
)
def test_the_return_address_can_only_be_a_path_on_this_site(
    given: str | None, expected: str
) -> None:
    assert safe_return_to(given) == expected


def test_only_known_providers_are_accepted() -> None:
    assert ensure_provider("spotify") == "spotify"
    with pytest.raises(UnknownProviderError):
        ensure_provider("myspace")


def test_the_provider_app_never_prints_its_secret() -> None:
    app = ProviderApp(client_id="id", client_secret="very-secret", redirect_uri="http://x/cb")
    assert "very-secret" not in repr(app)
    assert "very-secret" not in str(app)


# --- the settings that switch it on ------------------------------------------------


def _settings(*, connections: bool = False, **over: object) -> Settings:
    return app_settings(database_url=DEAD_URL, connections=connections).model_copy(update=over)


def test_spotify_is_offered_only_when_the_app_and_our_address_are_all_set() -> None:
    """The rule lives on the object in force (ADR-0128), fed here from the environment."""
    assert not from_settings(_settings()).configured
    assert from_settings(_settings(connections=True)).configured
    for missing in ("public_base_url", "spotify_client_id", "spotify_client_secret"):
        absent = _settings(connections=True).model_copy(update={missing: None})
        assert not from_settings(absent).configured
    assert not from_settings(
        _settings(
            public_base_url="http://127.0.0.1:5173",
            spotify_client_id="id",
            spotify_client_secret=SecretStr(""),
        )
    ).configured


def test_the_redirect_address_is_our_address_plus_the_callback_path() -> None:
    env_app = from_settings(_settings(connections=True))
    assert env_app.redirect_uri("spotify") == "http://127.0.0.1:5173/connect/spotify/callback"
    settings = _settings(public_base_url="https://tea.example.com/")
    assert (
        from_settings(settings).redirect_uri("spotify")
        == "https://tea.example.com/connect/spotify/callback"
    )


@pytest.mark.parametrize(
    ("raw", "kept"),
    [
        ("https://tea.example.com", "https://tea.example.com"),
        ("https://tea.example.com/", "https://tea.example.com"),
        ("http://127.0.0.1:5173", "http://127.0.0.1:5173"),
        ("", None),
        ("   ", None),
    ],
)
def test_the_public_address_is_an_origin_or_nothing(raw: str, kept: str | None) -> None:
    settings = Settings.model_validate(
        {**_settings().model_dump(), "public_base_url": raw, "secrets_key": "k" * 32}
    )
    assert settings.public_base_url == kept


@pytest.mark.parametrize(
    "raw",
    ["ftp://x.example", "tea.example.com", "https://tea.example.com/app", "https://x.example/?a=1"],
)
def test_a_public_address_that_is_not_an_origin_is_refused(raw: str) -> None:
    with pytest.raises(ValueError, match="PUBLIC_BASE_URL"):
        Settings.model_validate(
            {**_settings().model_dump(), "public_base_url": raw, "secrets_key": "k" * 32}
        )
