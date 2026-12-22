from __future__ import annotations

from pathlib import Path

import pytest
from scripts.reset_dev_db import ResetRefused, validate_target

URL = "postgresql://u:p@localhost:5432/dailytea"
DEV = {
    "environment": "development",
    "database_url": URL,
    "direct_url": URL,
    "confirm_database": "dailytea",
}


def test_development_target_is_accepted_without_side_effects(tmp_path: Path) -> None:
    target = validate_target(**DEV)
    assert target.database == "dailytea"
    backup = tmp_path / "dump"
    backup.write_text("backup")
    applied = validate_target(**DEV, backup_file=backup, apply=True)
    assert applied.backup_file == backup


@pytest.mark.parametrize(
    "override",
    [
        {"environment": "production"},
        {"environment": "test"},
        {
            "database_url": "postgresql://u:p@db.example.com:5432/dailytea",
            "direct_url": "postgresql://u:p@db.example.com:5432/dailytea",
        },
        {
            "database_url": "postgresql://u:p@localhost:5432/dailytea_test",
            "direct_url": "postgresql://u:p@localhost:5432/dailytea_test",
            "confirm_database": "dailytea_test",
        },
        {
            "database_url": "postgresql://u:p@localhost:5432/postgres",
            "direct_url": "postgresql://u:p@localhost:5432/postgres",
            "confirm_database": "postgres",
        },
        {"confirm_database": "wrong"},
        {"direct_url": "postgresql://u:p@localhost:5432/other"},
        {"database_url": "", "direct_url": ""},
    ],
)
def test_reset_refuses_non_development_or_ambiguous_targets(override: dict[str, str]) -> None:
    params = {**DEV, **override}
    with pytest.raises(ResetRefused):
        validate_target(
            environment=params["environment"],
            database_url=params["database_url"],
            direct_url=params["direct_url"],
            confirm_database=params["confirm_database"],
        )


def test_applied_reset_requires_existing_non_empty_backup(tmp_path: Path) -> None:
    with pytest.raises(ResetRefused):
        validate_target(**DEV, apply=True)
    missing = tmp_path / "missing.dump"
    with pytest.raises(ResetRefused):
        validate_target(**DEV, backup_file=missing, apply=True)
    empty = tmp_path / "empty.dump"
    empty.write_bytes(b"")
    with pytest.raises(ResetRefused):
        validate_target(**DEV, backup_file=empty, apply=True)


def test_cli_refuses_before_any_database_call(
    monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    from scripts import reset_dev_db

    class Settings:
        environment = "production"
        database_url = URL
        database_direct_url = URL

    monkeypatch.setattr("app.config.load_settings", lambda: Settings())
    assert reset_dev_db.main(["--confirm-database", "dailytea"]) == 2
    assert "refused" in capsys.readouterr().err
