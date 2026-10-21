"""Source settings rules (docs/adr/0014). Pure; no database."""

from __future__ import annotations

from typing import Any

import pytest

from app.core.sources.settings import (
    InvalidSettingsError,
    apply_update,
    read_only_fields,
    secret_fields,
    secret_status,
    validate_config,
)

SCHEMA: dict[str, Any] = {
    "type": "object",
    "additionalProperties": False,
    "required": ["url", "token"],
    "properties": {
        "url": {"type": "string", "readOnly": True},
        "full_text": {"type": "boolean", "default": True},
        "token": {"type": "string", "secret": True, "minLength": 1},
        "password": {"type": "string", "secret": True},
    },
}
STORED = {"url": "https://a.example/feed", "full_text": True}


def update(
    config: dict[str, Any],
    secrets: dict[str, str | None] | None = None,
    stored_secrets: dict[str, str] | None = None,
) -> tuple[dict[str, Any], dict[str, str]]:
    return apply_update(
        SCHEMA,
        stored_config=STORED,
        stored_secrets={"token": "s3cret"} if stored_secrets is None else stored_secrets,
        config=config,
        secrets=secrets or {},
    )


def codes(e: pytest.ExceptionInfo[InvalidSettingsError]) -> list[tuple[str, str]]:
    return [(err["field"], err["code"]) for err in e.value.errors]


def test_annotations_are_read_from_top_level_properties() -> None:
    assert secret_fields(SCHEMA) == {"token", "password"}
    assert read_only_fields(SCHEMA) == {"url"}


def test_secret_status_says_set_or_not_never_the_value() -> None:
    status = secret_status(SCHEMA, {"token": "s3cret"})
    assert status == {"password": False, "token": True}
    assert "s3cret" not in repr(status)


def test_config_is_replaced_and_secrets_kept_when_left_out() -> None:
    config, secrets = update({"url": STORED["url"], "full_text": False})
    assert config == {"url": STORED["url"], "full_text": False}
    assert secrets == {"token": "s3cret"}


def test_a_secret_is_set_replaced_and_cleared() -> None:
    _, secrets = update({}, {"password": "pw", "token": "new"})
    assert secrets == {"token": "new", "password": "pw"}
    _, secrets = update({}, {"password": None}, stored_secrets={"token": "t", "password": "pw"})
    assert secrets == {"token": "t"}


def test_a_required_secret_is_satisfied_by_the_stored_value() -> None:
    update({})  # token is required and stored: valid
    with pytest.raises(InvalidSettingsError) as e:
        update({}, {"token": None})
    assert codes(e) == [("token", "required")]


def test_a_read_only_field_left_out_keeps_its_stored_value() -> None:
    config, _ = update({"full_text": False})
    assert config["url"] == STORED["url"]


def test_a_read_only_field_cannot_change() -> None:
    with pytest.raises(InvalidSettingsError) as e:
        update({"url": "https://b.example/feed"})
    assert codes(e) == [("url", "read_only")]


def test_a_secret_cannot_arrive_in_config() -> None:
    with pytest.raises(InvalidSettingsError) as e:
        update({"token": "leaked"})
    assert codes(e) == [("token", "secret_in_config")]


def test_only_secret_fields_take_a_secret() -> None:
    with pytest.raises(InvalidSettingsError) as e:
        update({}, {"full_text": "x"})
    assert codes(e) == [("full_text", "not_a_secret")]


def test_schema_errors_name_the_field_and_keyword() -> None:
    with pytest.raises(InvalidSettingsError) as e:
        update({"full_text": "yes", "extra": 1}, {"token": ""})
    assert codes(e) == [
        ("extra", "additionalProperties"),
        ("full_text", "type"),
        ("token", "minLength"),
    ]


def test_errors_never_carry_the_offending_value() -> None:
    """A bad value can be a secret (§13): errors hold the field and keyword only."""
    with pytest.raises(InvalidSettingsError) as e:
        update({}, {"token": ""})
    with pytest.raises(InvalidSettingsError) as e2:
        apply_update(
            {
                "type": "object",
                "properties": {"pin": {"type": "string", "secret": True, "pattern": "^\\d+$"}},
            },
            stored_config={},
            stored_secrets={},
            config={},
            secrets={"pin": "hunter2"},
        )
    assert "hunter2" not in repr(e2.value.errors) and "hunter2" not in str(e2.value)
    assert all(set(err) == {"field", "code"} for err in e.value.errors + e2.value.errors)


def test_validate_config_on_a_valid_document_is_empty() -> None:
    assert validate_config(SCHEMA, {"url": "u", "token": "t"}) == []
