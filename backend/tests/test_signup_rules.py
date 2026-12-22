"""Signup input rules and the signup route's request validation.

Fast tests only: nothing here reaches Postgres. The route tests use bodies that
are rejected before the database is touched.
"""

from __future__ import annotations

from collections.abc import Iterator

import pytest
from fastapi.testclient import TestClient

from app.core.auth.errors import InvalidEmailError, InvalidTimezoneError, InvalidUsernameError
from app.core.auth.signup_rules import normalize_email, normalize_username, resolve_timezone
from tests.test_main import make_settings

# ----------------------------------------------------------------- username


def test_username_is_trimmed_and_lowercased() -> None:
    assert normalize_username("  Alice_01 ") == "alice_01"


def test_long_usernames_are_accepted() -> None:
    assert normalize_username("a" * 500) == "a" * 500


@pytest.mark.parametrize("bad", ["ab", "has space", "dash-ed", "admin", "ADMIN", "", "é" * 4])
def test_bad_usernames_are_rejected(bad: str) -> None:
    with pytest.raises(InvalidUsernameError):
        normalize_username(bad)


def test_trailing_newline_is_not_smuggled_past_the_pattern() -> None:
    # Inside the string, not trimmable: `$` would have accepted this.
    with pytest.raises(InvalidUsernameError):
        normalize_username("abc\ndef")


# -------------------------------------------------------------------- email


@pytest.mark.parametrize("blank", [None, "", "   "])
def test_blank_email_becomes_none(blank: str | None) -> None:
    assert normalize_email(blank) is None


def test_email_is_trimmed_and_otherwise_kept_as_typed() -> None:
    assert normalize_email(" Ann@example.com ") == "Ann@example.com"


@pytest.mark.parametrize(
    "bad", ["nope", "a@b", "a b@example.com", "@c.de", "a@" + "b" * 250 + ".com"]
)
def test_bad_emails_are_rejected(bad: str) -> None:
    with pytest.raises(InvalidEmailError):
        normalize_email(bad)


# ----------------------------------------------------------------- timezone


def test_timezone_defaults_to_the_instance_value() -> None:
    assert resolve_timezone(None, default="Europe/Paris") == "Europe/Paris"


def test_known_timezone_is_kept() -> None:
    assert resolve_timezone("America/New_York", default="UTC") == "America/New_York"


@pytest.mark.parametrize("bad", ["Mars/Olympus", "", "../etc/passwd"])
def test_unknown_timezone_is_rejected(bad: str) -> None:
    with pytest.raises(InvalidTimezoneError):
        resolve_timezone(bad, default="UTC")


# -------------------------------------------------------- route: validation


@pytest.fixture()  # Local, not `api`: a sync TestClient for signup validation, no database.
def client() -> Iterator[TestClient]:
    from app.main import create_app

    with TestClient(create_app(make_settings())) as c:
        yield c


def test_unknown_field_is_rejected_so_role_cannot_be_chosen(client: TestClient) -> None:
    r = client.post(
        "/v1/signup",
        json={"username": "alice", "password": "correct horse battery", "role": "admin"},
    )
    assert r.status_code == 422
    assert r.headers["content-type"].startswith("application/problem+json")
    body = r.json()
    assert body["code"] == "validation_error"
    assert {"field": "role", "code": "extra_forbidden", "pointer": "/role"} in body["errors"]


def test_validation_error_does_not_echo_the_password(client: TestClient) -> None:
    secret = "hunter2-hunter2-hunter2"
    r = client.post("/v1/signup", json={"username": 123, "password": secret, "role": "admin"})
    assert r.status_code == 422
    assert secret not in r.text


def test_missing_password_is_a_validation_error(client: TestClient) -> None:
    r = client.post("/v1/signup", json={"username": "alice"})
    assert r.status_code == 422
    assert r.json()["errors"] == [{"field": "password", "code": "missing", "pointer": "/password"}]
