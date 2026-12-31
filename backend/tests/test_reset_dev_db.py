from pathlib import Path
from types import SimpleNamespace

import pytest
from scripts import reset_dev_db

from app.db_targets import ResetPreflight, ResetRefused

URL = "postgresql://u:p@localhost:5432/dailytea"


class Settings:
    environment = "development"
    database_url = URL
    database_direct_url = URL
    test_database_url = None


def _settings(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr("app.config.load_settings", lambda: Settings())


def _stub_manifest(monkeypatch: pytest.MonkeyPatch) -> None:
    def verify(path: Path, settings: object, identity: object) -> SimpleNamespace:
        return SimpleNamespace(database=identity, code_sha="a" * 40, dump_sha256="b" * 64)

    monkeypatch.setattr(reset_dev_db, "verify_reset_backup", verify)


def test_uses_shared_guard() -> None:
    from app import db_targets

    assert "validate_target" not in vars(reset_dev_db)
    assert reset_dev_db.validate_reset_target is db_targets.validate_reset_target
    assert reset_dev_db.preflight_reset_target is db_targets.preflight_reset_target


def test_plan_validates_without_opening_a_database(
    monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    _settings(monkeypatch)
    monkeypatch.setattr(reset_dev_db, "preflight", lambda t: pytest.fail("preflight ran"))
    assert reset_dev_db.main(["--confirm-database", "dailytea"]) == 0
    assert "database dailytea" in capsys.readouterr().out


def test_apply_preflights_before_dropping(
    monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str], tmp_path: Path
) -> None:
    _settings(monkeypatch)
    _stub_manifest(monkeypatch)
    backup = tmp_path / "dump"
    backup.write_text("backup")
    calls: list[str] = []
    monkeypatch.setattr(
        reset_dev_db, "preflight", lambda t: calls.append("preflight") or ResetPreflight(3, 0)
    )
    monkeypatch.setattr(reset_dev_db, "reset_database", lambda t: calls.append("reset"))
    argv = ["--apply", "--confirm-database", "dailytea", "--backup-file", str(backup)]
    assert reset_dev_db.main(argv) == 0
    assert calls == ["preflight", "reset"]
    out = capsys.readouterr().out
    assert "verified backup:" in out
    assert "preflight: tables=3 other_sessions=0" in out


@pytest.mark.parametrize(
    "attribute,value", [("environment", "production"), ("test_database_url", URL)]
)
def test_cli_refuses_before_any_database_call(
    monkeypatch: pytest.MonkeyPatch,
    capsys: pytest.CaptureFixture[str],
    attribute: str,
    value: str,
) -> None:
    _settings(monkeypatch)
    monkeypatch.setattr(Settings, attribute, value)
    monkeypatch.setattr(reset_dev_db, "reset_database", lambda t: pytest.fail("reset ran"))
    assert reset_dev_db.main(["--confirm-database", "dailytea"]) == 2
    assert "refused" in capsys.readouterr().err


def test_preflight_refusal_aborts_before_dropping(
    monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str], tmp_path: Path
) -> None:
    _settings(monkeypatch)
    _stub_manifest(monkeypatch)
    backup = tmp_path / "dump"
    backup.write_text("backup")

    def refuse(target: object) -> None:
        raise ResetRefused("other client sessions")

    monkeypatch.setattr(reset_dev_db, "preflight", refuse)
    monkeypatch.setattr(reset_dev_db, "reset_database", lambda t: pytest.fail("reset ran"))
    argv = ["--apply", "--confirm-database", "dailytea", "--backup-file", str(backup)]
    assert reset_dev_db.main(argv) == 2
    assert "other client sessions" in capsys.readouterr().err
