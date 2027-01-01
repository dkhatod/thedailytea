"""Source settings rules: apply a user's edit to a source (docs/plugins.md).

Pure functions: no database, no network. The plugin's `config.schema.json`
is the contract. Two annotations on its top-level properties matter here:

- `"secret": true` — write-only. Stored encrypted, apart from `config`, and
  never returned. A request sets one (a string), clears one (`null`) or keeps
  it (absent).
- `"readOnly": true` — identity. Shown, never changed: a different value
  means a different source, which the user adds instead.

Validation errors carry the field and the JSON Schema keyword only, never the
offending value: the value can be a secret (§13: no secret/content logging).
"""

from __future__ import annotations

from typing import Any

from jsonschema import Draft202012Validator
from jsonschema.exceptions import ValidationError

from app.core.errors import AppError
from app.core.nul import nul_errors


class InvalidSettingsError(AppError):
    """A settings edit the schema, or the rules above, refuse.

    `errors` is a list of `{field, code}`. `code` is a JSON Schema keyword
    (`type`, `required`, ...) or one of `secret_in_config`, `not_a_secret`,
    `read_only`.
    """

    code = "invalid_settings"
    http_status = 422

    def __init__(self, errors: list[dict[str, str]]) -> None:
        super().__init__("settings are not valid")
        self.errors = errors


class InvalidConfigError(AppError):
    """A source-creation config the plugin's schema refuses.

    Creation is where read-only identity fields (a city, an address) are set,
    so the same `{field, code}` list travels back to the form that typed it.
    """

    code = "invalid_config"
    http_status = 422

    def __init__(self, errors: list[dict[str, str]]) -> None:
        super().__init__("the source settings are not valid")
        self.errors = errors


def _properties(schema: dict[str, Any]) -> dict[str, Any]:
    properties = schema.get("properties", {})
    return properties if isinstance(properties, dict) else {}


def secret_fields(schema: dict[str, Any]) -> set[str]:
    """Top-level properties marked `"secret": true`."""
    return {
        name
        for name, prop in _properties(schema).items()
        if isinstance(prop, dict) and prop.get("secret") is True
    }


def read_only_fields(schema: dict[str, Any]) -> set[str]:
    """Top-level properties marked `"readOnly": true`."""
    return {
        name
        for name, prop in _properties(schema).items()
        if isinstance(prop, dict) and prop.get("readOnly") is True
    }


def secret_status(schema: dict[str, Any], stored_secrets: dict[str, str]) -> dict[str, bool]:
    """For each secret field, whether a value is stored. Never the value."""
    return {name: name in stored_secrets for name in sorted(secret_fields(schema))}


def _field(error: ValidationError) -> str:
    """The field an error is about. `required` and `additionalProperties`
    errors sit on the parent object, so the name comes from the instance."""
    path = [str(p) for p in error.absolute_path]
    instance = error.instance if isinstance(error.instance, dict) else {}
    if error.validator == "required" and isinstance(error.validator_value, list):
        missing = [name for name in error.validator_value if name not in instance]
        path += missing[:1]
    elif error.validator == "additionalProperties":
        known = _properties(error.schema) if isinstance(error.schema, dict) else {}
        extra = sorted(name for name in instance if name not in known)
        path += extra[:1]
    return ".".join(path)


def validate_config(schema: dict[str, Any], document: dict[str, Any]) -> list[dict[str, str]]:
    """Schema errors for `document`, as `{field, code}`, in a stable order."""
    validator = Draft202012Validator(schema)
    errors = [
        {"field": _field(e), "code": str(e.validator)} for e in validator.iter_errors(document)
    ]
    return sorted(errors, key=lambda e: (e["field"], e["code"]))


def with_defaults(schema: dict[str, Any], document: dict[str, Any]) -> dict[str, Any]:
    """`document` with each absent property's declared default filled in.

    Creation goes through this so a stored config is **explicit**: the default
    lives in the schema (one home), the settings card shows a real value, and
    the plugin's own fallback is only for rows written before this rule.
    """
    result = dict(document)
    for name, prop in _properties(schema).items():
        if name in result or not isinstance(prop, dict) or "default" not in prop:
            continue
        result[name] = prop["default"]
    return result


def validate_create(schema: dict[str, Any], document: dict[str, Any]) -> dict[str, Any]:
    """The config to store for a **new** source, or `InvalidConfigError`.

    Creation is the second door into the `sources` table and it carries the
    same guards as an edit (`apply_update`), because a door that skips a guard
    is the bug class:

    - a `"secret": true` field never reaches the plain `config` column — it
      would be stored unencrypted (docs/plugins.md);
    - an absent field takes its schema default, so defaults have one home;
    - the document must satisfy the schema, read-only identity fields included
      (creation is where they are set).
    """
    errors = [
        {"field": name, "code": "secret_in_config"}
        for name in sorted(document)
        if name in secret_fields(schema)
    ]
    errors += nul_errors(document)
    if errors:
        raise InvalidConfigError(errors)
    config = with_defaults(schema, document)
    errors = validate_config(schema, config)
    if errors:
        raise InvalidConfigError(errors)
    return config


def apply_update(
    schema: dict[str, Any],
    *,
    stored_config: dict[str, Any],
    stored_secrets: dict[str, str],
    config: dict[str, Any],
    secrets: dict[str, str | None],
) -> tuple[dict[str, Any], dict[str, str]]:
    """The new `(config, secrets)` after an edit, or `InvalidSettingsError`.

    `config` is the whole non-secret document (replace, not merge). A
    read-only field left out keeps its stored value. The schema check runs on
    config and secrets together, so a required secret is satisfied by one
    already stored.
    """
    secret = secret_fields(schema)
    errors: list[dict[str, str]] = []
    errors += [{"field": k, "code": "secret_in_config"} for k in sorted(config) if k in secret]
    errors += [{"field": k, "code": "not_a_secret"} for k in sorted(secrets) if k not in secret]
    # The config as sent, scanned whole: a stored read-only value restored
    # below is trusted (it is already in jsonb), a sent one is not.
    errors += nul_errors(config)

    new_config = dict(config)
    for name in sorted(read_only_fields(schema)):
        if name in config and config[name] != stored_config.get(name):
            errors.append({"field": name, "code": "read_only"})
        elif name in stored_config:
            new_config[name] = stored_config[name]
    if errors:
        raise InvalidSettingsError(errors)

    new_secrets = {k: v for k, v in stored_secrets.items() if k in secret}
    for name, value in secrets.items():
        if value is None:
            new_secrets.pop(name, None)
        else:
            new_secrets[name] = value

    errors = validate_config(schema, {**new_config, **new_secrets})
    if errors:
        raise InvalidSettingsError(errors)
    return new_config, new_secrets
