"""`chosen_test_url` owns the selected test database URL for setup.

`configure_env` and `provision_test_database` must ask it instead of reading
`choices.test_url` directly.
"""

from __future__ import annotations

from pathlib import Path

import pytest
from scripts import setup

CHOSEN = "postgresql://chosen:secret@db.example:5432/tdt_test"
DIRECT = "postgresql://direct:secret@other.example:5432/other"


def _choices() -> setup.Choices:
    return setup.Choices(
        app_db=setup.APP_DB_NONE,
        test_db=setup.TEST_DB_URL,
        test_db_explicit=True,
        local={"user": "u", "password": "p", "db": "d", "port": "5432"},
        cloud_url="",
        direct_url="",
        test_url=DIRECT,
    )


def test_configure_env_writes_the_owner_chosen_url(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    (tmp_path / ".env.example").write_text("SECRETS_KEY=placeholder\n", encoding="utf-8")
    monkeypatch.setattr(setup, "ROOT", tmp_path)
    monkeypatch.setattr(setup, "chosen_test_url", lambda choices: CHOSEN)
    assert setup.configure_env(setup.Report(), choices=_choices(), force=False)
    assert f"TEST_DATABASE_URL={CHOSEN}" in (tmp_path / ".env").read_text()


def test_provision_test_database_migrates_the_owner_chosen_url(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.setattr(setup, "chosen_test_url", lambda choices: CHOSEN)
    urls: list[str] = []
    monkeypatch.setattr(
        setup, "apply_migrations", lambda report, url, *, label: urls.append(url) or True
    )
    assert setup.provision_test_database(setup.Report(), _choices())
    assert urls == [CHOSEN]
