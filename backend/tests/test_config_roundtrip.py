"""A settings object round-trips its own dump.

`validation_alias` replaces the field name as an accepted input key unless the model says
otherwise, and `extra="forbid"` turns the rejected name into an error. So without
`validate_by_name` on `Settings`, every dump→validate path dies on the six alias-bearing
fields (the corpus locations, the telemetry directory, the master switch and the kinds
selector): a queue payload, a
`model_copy(update=...)`, and the connection rule that re-validates an app's settings —
which is how `test_connections_rules.py` found it. The promise is the round trip, not the
one caller, so each aliased field is proved separately and then all at once.
"""

from __future__ import annotations

from pathlib import Path
from typing import Any

import pytest

from app.config import MIN_SECRETS_KEY_BYTES, Settings

VALID_KEY = "k" * MIN_SECRETS_KEY_BYTES
VALID_URL = "postgresql://user:pw@localhost:5432/dailytea"

#: Every field `app/config.py` gives a `validation_alias` instead of its own name.
ALIASED_FIELDS = (
    "corpus_dir",
    "refetched_corpus",
    "measured_corpus",
    "telemetry",
    "telemetry_dir",
    "telemetry_kinds",
)


def test_aliased_fields_names_every_field_with_a_validation_alias() -> None:
    """A new aliased field on `Settings` must be listed here, not silently skipped."""
    aliased = {
        name
        for name, info in Settings.model_fields.items()
        if info.validation_alias is not None
    }
    assert set(ALIASED_FIELDS) == aliased


def make_settings(**overrides: Any) -> Settings:
    """Valid required fields plus per-test overrides (deliberately loose, as in `test_config`)."""
    base: dict[str, Any] = {"database_url": VALID_URL, "secrets_key": VALID_KEY}
    return Settings(**{**base, **overrides})


def aliased_values(root: Path) -> dict[str, Any]:
    """A non-default value for every alias-bearing field, under a test's own root."""
    return {
        "corpus_dir": root / "corpus",
        "refetched_corpus": root / "refetched",
        "measured_corpus": root / "measured",
        "telemetry": False,
        "telemetry_dir": str(root / "performance"),
        "telemetry_kinds": "jobs,http",
    }


@pytest.mark.parametrize("field", ALIASED_FIELDS)
def test_a_settings_instance_round_trips_its_own_dump(field: str, tmp_path: Path) -> None:
    """`Settings.model_validate(s.model_dump())` is `s`, alias-bearing field or not."""
    settings = make_settings(**{field: aliased_values(tmp_path)[field]})
    assert Settings.model_validate(settings.model_dump()) == settings


def test_every_alias_bearing_field_round_trips_together(tmp_path: Path) -> None:
    """The whole dump at once: one rejected name must not hide behind another."""
    values = aliased_values(tmp_path)
    settings = make_settings(**values)
    round_tripped = Settings.model_validate(settings.model_dump())
    assert round_tripped == settings
    assert all(getattr(round_tripped, field) == value for field, value in values.items())


def test_the_alias_still_names_the_env_var(monkeypatch: pytest.MonkeyPatch, tmp_path: Path) -> None:
    """The TDT_ spelling is still how an operator sets these; the field name is the fallback."""
    monkeypatch.setenv("TDT_CORPUS_DIR", str(tmp_path / "from-alias"))
    assert make_settings().corpus_dir == tmp_path / "from-alias"
