"""Local PostgreSQL backup, verify and restore-drill orchestration."""

from __future__ import annotations

import json
import sys
import uuid
from copy import deepcopy
from dataclasses import replace
from datetime import UTC, datetime
from pathlib import Path
from typing import Any

import pytest

from app.config import MIN_SECRETS_KEY_BYTES, Settings
from app.db_targets import TargetRefused
from app.services import reader_plan
from app.services.artifact_contract import compute_manifest_digest
from app.services.artifact_manifest import build_artifact_manifest

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT))

from scripts.backup.edition import verify_edition_payload  # noqa: E402
from scripts.backup.manifest import BackupAsset  # noqa: E402
from scripts.db_backup import (  # noqa: E402
    MANIFEST_VERSION,
    AssetChecksumMismatch,
    AssetMissing,
    BackupDisabled,
    BackupRefused,
    ChecksumMismatch,
    CodeShaMismatch,
    EditionReopenFailed,
    ManifestInvalid,
    RestoreFailed,
    RestoreReadback,
    ToolFailed,
    ToolResult,
    WrongSecretsKey,
    backup_database,
    file_sha256,
    main,
    restore_drill,
    secrets_key_fingerprint,
    verify_backup,
)

KEY = "k" * MIN_SECRETS_KEY_BYTES
OTHER_KEY = "z" * MIN_SECRETS_KEY_BYTES
PASSWORD = "s3cret-pw"
ITEM_SENTINEL = "PRIVATE-ITEM-CONTENT-SENTINEL"
DEV_URL = f"postgresql://dailytea:{PASSWORD}@localhost:5432/dailytea"
CODE_SHA = "a" * 40
NOW = datetime(2026, 12, 22, 12, 0, tzinfo=UTC)


def make_settings(tmp_path: Path, **overrides: Any) -> Settings:
    base: dict[str, Any] = {
        "database_url": DEV_URL,
        "secrets_key": KEY,
        "environment": "development",
        "allowed_origins": "https://tea.example.com",
        "test_database_url": None,
        "db_backup_dir": tmp_path / "backups",
        "db_erasure_tombstone_file": tmp_path / "erasure-tombstones.jsonl",
        "db_backup_verify_after_dump": False,
    }
    if overrides.get("environment") == "production":
        base["database_direct_url"] = "postgresql://dailytea:direct-pw@localhost:5433/dailytea"
    return Settings(**{**base, **overrides})


class FakeRunner:
    def __init__(
        self,
        *,
        dump_bytes: bytes = b"PGDMP-fake-dump",
        fail: bool = False,
        stderr: str = "",
        write_dump: bool = True,
    ) -> None:
        self.calls: list[tuple[list[str], dict[str, str]]] = []
        self.dump_bytes = dump_bytes
        self.fail = fail
        self.stderr = stderr
        self.write_dump = write_dump

    def __call__(self, argv: list[str], env: dict[str, str]) -> ToolResult:
        self.calls.append((list(argv), dict(env)))
        if argv[0].endswith("pg_dump"):
            if self.fail:
                return ToolResult(1, "", self.stderr)
            if self.write_dump:
                target = Path(argv[argv.index("--file") + 1])
                target.write_bytes(self.dump_bytes)
            return ToolResult(0, "", "")
        if argv[0].endswith("pg_restore"):
            if self.fail:
                return ToolResult(1, "", self.stderr)
            return ToolResult(0, "", "")
        raise AssertionError(f"unexpected tool {argv[0]}")


def fake_readback(table_count: int):
    def read(scratch_url: str, manifest: Any, settings: Settings) -> RestoreReadback:
        return RestoreReadback(table_count=table_count, secrets_checked=0)

    return read


def run_backup(settings: Settings, runner: FakeRunner, **kwargs: Any):
    return backup_database(
        settings,
        code_sha=CODE_SHA,
        code_dirty=False,
        now=NOW,
        table_count=7,
        runner=runner,
        **kwargs,
    )


def test_backup_writes_custom_dump_and_manifest_with_code_sha_and_checksums(tmp_path: Path) -> None:
    runner = FakeRunner()
    settings = make_settings(tmp_path)
    result = run_backup(settings, runner)
    assert result.dump_path.is_file()
    assert result.manifest_path.is_file()
    manifest = result.manifest
    assert manifest.version == MANIFEST_VERSION
    assert manifest.code_sha == CODE_SHA
    assert manifest.code_dirty is False
    assert manifest.dump_sha256 == file_sha256(result.dump_path)
    assert manifest.dump_bytes == len(runner.dump_bytes)
    assert manifest.table_count == 7
    assert manifest.created_at == "2026-12-22T12:00:00Z"
    assert manifest.expires_at == "2027-01-21T12:00:00Z"
    assert manifest.retention_days == 30
    assert manifest.secrets_key_fingerprint == secrets_key_fingerprint(KEY)
    assert manifest.database.database == "dailytea"
    raw = json.loads(result.manifest_path.read_text())
    assert raw["code_sha"] == CODE_SHA
    assert raw["dump_sha256"] == manifest.dump_sha256
    text = json.dumps(raw)
    for forbidden in (KEY, PASSWORD, ITEM_SENTINEL):
        assert forbidden not in text
    dump_argv, dump_env = runner.calls[0]
    assert dump_argv[0].endswith("pg_dump")
    assert "--format=custom" in dump_argv or "-F" in dump_argv
    assert "--no-password" in dump_argv
    assert PASSWORD not in " ".join(dump_argv)
    assert dump_env["PGPASSWORD"] == PASSWORD
    assert dump_env["PGDATABASE"] == "dailytea"


def test_backup_is_disabled_and_runs_nothing_when_switch_is_off(tmp_path: Path) -> None:
    runner = FakeRunner()
    settings = make_settings(tmp_path, db_backup_enabled=False)
    with pytest.raises(BackupDisabled):
        run_backup(settings, runner)
    assert runner.calls == []


def test_backup_refuses_non_dev_non_prod_target_before_running_pg_dump(tmp_path: Path) -> None:
    runner = FakeRunner()
    for url in (
        "postgresql://u:p@localhost:5432/dailytea_test",
        "postgresql://u:p@db.example.com:5432/dailytea",
        "postgresql://u:p@localhost:5432/dailytea_prod",
        "postgresql://u:p@localhost:5432/postgres",
    ):
        with pytest.raises(TargetRefused):
            run_backup(make_settings(tmp_path, database_url=url), runner)
    assert runner.calls == []


def test_backup_verify_after_dump_default_runs_verify(tmp_path: Path) -> None:
    runner = FakeRunner()
    settings = make_settings(tmp_path, db_backup_verify_after_dump=True)
    result = run_backup(settings, runner)
    assert result.manifest.dump_sha256
    tools = [argv[1] for argv, _env in runner.calls]
    assert "--list" in tools
    assert any(argv[0].endswith("pg_restore") for argv, _env in runner.calls)


def test_backup_tool_failure_suppresses_output_and_removes_partial_dump(tmp_path: Path) -> None:
    runner = FakeRunner(
        fail=True, stderr=f"boom {KEY} {PASSWORD} {ITEM_SENTINEL} postgresql://u:{PASSWORD}@h/db"
    )
    settings = make_settings(tmp_path)
    with pytest.raises(ToolFailed) as caught:
        run_backup(settings, runner)
    message = str(caught.value)
    for forbidden in (KEY, PASSWORD, ITEM_SENTINEL):
        assert forbidden not in message
    assert "exit code 1" in message
    assert list((tmp_path / "backups").glob("*.dump")) == []


def test_verify_checks_checksum_key_code_sha_and_manifest_shape(tmp_path: Path) -> None:
    runner = FakeRunner()
    settings = make_settings(tmp_path)
    result = run_backup(settings, runner)
    verified = verify_backup(
        result.manifest_path, settings, expected_code_sha=CODE_SHA, runner=runner
    )
    assert verified.dump_sha256 == result.manifest.dump_sha256

    result.dump_path.write_bytes(b"tampered")
    with pytest.raises(ChecksumMismatch):
        verify_backup(result.manifest_path, settings, expected_code_sha=CODE_SHA, runner=runner)
    result.dump_path.write_bytes(runner.dump_bytes)
    with pytest.raises(WrongSecretsKey):
        verify_backup(
            result.manifest_path,
            make_settings(tmp_path, secrets_key=OTHER_KEY),
            expected_code_sha=CODE_SHA,
            runner=runner,
        )
    with pytest.raises(CodeShaMismatch):
        verify_backup(result.manifest_path, settings, expected_code_sha="b" * 40, runner=runner)

    data = json.loads(result.manifest_path.read_text())
    data["dump_file"] = "../escape.dump"
    result.manifest_path.write_text(json.dumps(data))
    with pytest.raises(ManifestInvalid):
        verify_backup(result.manifest_path, settings, expected_code_sha=CODE_SHA, runner=runner)
    result.manifest_path.write_text("{not-json")
    with pytest.raises(ManifestInvalid):
        verify_backup(result.manifest_path, settings, expected_code_sha=CODE_SHA, runner=runner)
    result.dump_path.unlink()
    result.manifest_path.write_text(
        json.dumps(replace(result.manifest, dump_file=result.dump_path.name).to_dict())
    )
    with pytest.raises(ManifestInvalid):
        verify_backup(result.manifest_path, settings, expected_code_sha=CODE_SHA, runner=runner)


def test_wrong_key_refuses_restore_before_any_pg_restore_run(tmp_path: Path) -> None:
    runner = FakeRunner()
    settings = make_settings(tmp_path)
    result = run_backup(settings, runner)
    runner.calls.clear()
    scratch = "postgresql://dailytea:pw@localhost:5432/tdt_restore_drill"
    with pytest.raises(WrongSecretsKey):
        restore_drill(
            result.manifest_path,
            make_settings(tmp_path, secrets_key=OTHER_KEY),
            scratch_url=scratch,
            runner=runner,
            readback=fake_readback(7),
        )
    assert runner.calls == []


def test_restore_drill_refuses_non_scratch_or_production_destination(tmp_path: Path) -> None:
    runner = FakeRunner()
    settings = make_settings(tmp_path)
    result = run_backup(settings, runner)
    runner.calls.clear()
    for environment, scratch in (
        ("production", "postgresql://u:p@localhost:5432/tdt_restore_x"),
        ("development", "postgresql://u:p@localhost:5432/dailytea"),
        ("development", "postgresql://u:p@db.example.com:5432/tdt_restore_x"),
    ):
        with pytest.raises(TargetRefused):
            restore_drill(
                result.manifest_path,
                make_settings(tmp_path, environment=environment),
                scratch_url=scratch,
                expected_code_sha=CODE_SHA,
                runner=runner,
                readback=fake_readback(7),
            )
    assert runner.calls == []


def test_restore_drill_runs_pg_restore_into_scratch_and_verifies_readback(tmp_path: Path) -> None:
    runner = FakeRunner()
    settings = make_settings(tmp_path)
    result = run_backup(settings, runner)
    runner.calls.clear()
    scratch = "postgresql://dailytea:s3cret-pw@localhost:5432/tdt_restore_drill"
    restored = restore_drill(
        result.manifest_path,
        settings,
        scratch_url=scratch,
        expected_code_sha=CODE_SHA,
        runner=runner,
        readback=fake_readback(7),
    )
    assert restored.destination.database == "tdt_restore_drill"
    assert restored.readback.table_count == 7
    assert len(runner.calls) == 2
    assert "--list" in runner.calls[0][0]
    argv, env = runner.calls[-1]
    assert argv[0].endswith("pg_restore")
    assert "--no-owner" in argv and "--exit-on-error" in argv and "--single-transaction" in argv
    assert str(result.dump_path) in argv
    assert PASSWORD not in " ".join(argv)
    assert env["PGDATABASE"] == "tdt_restore_drill"


def test_restore_readback_failure_is_refused_and_sanitized(tmp_path: Path) -> None:
    runner = FakeRunner()
    settings = make_settings(tmp_path)
    result = run_backup(settings, runner)
    runner.calls.clear()
    scratch = "postgresql://dailytea:s3cret-pw@localhost:5432/tdt_restore_drill"

    def wrong_count(scratch_url: str, manifest: Any, settings: Settings) -> RestoreReadback:
        raise RestoreFailed("restored table count 2 != expected 7")

    with pytest.raises(RestoreFailed):
        restore_drill(
            result.manifest_path,
            settings,
            scratch_url=scratch,
            expected_code_sha=CODE_SHA,
            runner=runner,
            readback=wrong_count,
        )
    failing = FakeRunner(fail=True, stderr=f"{PASSWORD} {KEY} {ITEM_SENTINEL}")
    with pytest.raises(ToolFailed) as caught:
        restore_drill(
            result.manifest_path,
            settings,
            scratch_url=scratch,
            expected_code_sha=CODE_SHA,
            runner=failing,
            readback=fake_readback(7),
        )
    message = str(caught.value)
    for forbidden in (PASSWORD, KEY, ITEM_SENTINEL):
        assert forbidden not in message
    assert "exit code 1" in message


def test_cli_backup_verify_restore_prints_no_secrets_or_item_content(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    from scripts import db_backup as module

    runner = FakeRunner()
    monkeypatch.setattr(module, "_default_runner", runner)
    settings = make_settings(tmp_path, db_backup_verify_after_dump=True)
    monkeypatch.setattr(
        module, "code_state", lambda: type("S", (), {"sha": CODE_SHA, "dirty": False})()
    )
    monkeypatch.setattr(module, "_user_table_count", lambda url: 7)
    assert main(["backup"], settings=settings) == 0
    out, err = capsys.readouterr()
    assert "manifest:" in out
    for forbidden in (KEY, PASSWORD, ITEM_SENTINEL):
        assert forbidden not in out and forbidden not in err
    manifests = sorted(settings.db_backup_dir.glob("*.manifest.json"))
    assert len(manifests) == 1
    assert main(["verify", "--manifest", str(manifests[0])], settings=settings) == 0
    out, err = capsys.readouterr()
    for forbidden in (KEY, PASSWORD, ITEM_SENTINEL):
        assert forbidden not in out and forbidden not in err

    from scripts import db_backup as backup_module

    monkeypatch.setattr(
        backup_module,
        "read_restored_database",
        lambda scratch_url, manifest, settings, **kwargs: RestoreReadback(7, 0),
    )
    assert (
        main(
            ["restore", "--manifest", str(manifests[0]), "--scratch-database", "tdt_restore_cli"],
            settings=settings,
        )
        == 0
    )
    out, err = capsys.readouterr()
    assert "tdt_restore_cli" in out
    for forbidden in (KEY, PASSWORD, ITEM_SENTINEL):
        assert forbidden not in out and forbidden not in err


def test_cli_refuses_with_exit_two_and_a_safe_message(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    settings = make_settings(tmp_path, environment="production")
    assert main(["backup"], settings=settings) == 2
    out, err = capsys.readouterr()
    assert "refused" in err
    assert PASSWORD not in out and PASSWORD not in err
    assert KEY not in out and KEY not in err


def _edition_payload() -> tuple[
    dict[str, Any], dict[str, Any], dict[tuple[str, int], tuple[bytes, str]], dict[str, BackupAsset]
]:
    plan: dict[str, Any] = {
        "schema_version": "15",
        "edition_id": "00000000-0000-0000-0000-000000000001",
        "frame_id": "a4",
        "pages": [
            {
                "n": 1,
                "role": "lead",
                "primitives": [
                    {
                        "type": "text",
                        "x_px": 10,
                        "y_px": 20,
                        "w_px": 40,
                        "h_px": 10,
                        "lines": ["A keepsake line"],
                    }
                ],
            }
        ],
        "reading_order": [],
    }
    built = reader_plan.wire_artifacts(plan)
    wire_rows = [
        {"frame_id": "a4", "page_n": page_n, "gzip": wire.gzip, "etag": wire.etag}
        for page_n, wire in sorted(built.items())
    ]
    font_name = "newsreader-400-opsz16.woff2"
    font_path = ROOT / "frontend" / "static" / "fonts" / "curated" / font_name
    font_sha = file_sha256(font_path)
    manifest = build_artifact_manifest(
        edition={
            "id": "00000000-0000-0000-0000-000000000001",
            "paper_id": "00000000-0000-0000-0000-000000000002",
            "number": 1,
            "local_date": "2026-12-22",
            "composed_at": "2026-12-22T12:00:00Z",
            "trigger": "manual",
            "scheduled_slot": None,
        },
        style_snapshot={},
        source_snapshot={},
        composition_version="curated/13",
        plan_schema_version=15,
        renderer_version="page-plan/15",
        page_plans={"a4": plan},
        wire_artifacts=wire_rows,
        fonts=[
            {
                "cut": "body",
                "file": font_name,
                "typeface": "Newsreader",
                "licence": "OFL-1.1",
                "sha256": font_sha,
            }
        ],
    )
    wires = {("a4", page_n): (wire.gzip, wire.etag) for page_n, wire in built.items()}
    assets = {
        f"frontend/static/fonts/curated/{font_name}": BackupAsset(
            path=f"frontend/static/fonts/curated/{font_name}",
            sha256=font_sha,
            bytes=font_path.stat().st_size,
        )
    }
    return manifest, plan, wires, assets


def test_owned_edition_reopen_passes_clean_and_fails_on_plan_wire_manifest_or_font_tamper() -> None:
    manifest, plan, wires, assets = _edition_payload()
    binding = {
        "edition_id": manifest["edition"]["id"],
        "paper_id": manifest["edition"]["paper_id"],
    }
    reopened = verify_edition_payload(
        manifest=manifest, plans={"a4": plan}, wires=wires, assets=assets, **binding
    )
    assert reopened.frames == 1
    assert reopened.pages == 1
    assert reopened.primitives == 1
    assert reopened.fonts_checked == 1
    assert reopened.assets_checked == 1
    assert reopened.wire_bytes > 0 and reopened.projection_bytes > 0

    altered_plan = deepcopy(plan)
    altered_plan["pages"][0]["primitives"][0]["x_px"] = 11
    with pytest.raises(EditionReopenFailed):
        verify_edition_payload(
            manifest=manifest, plans={"a4": altered_plan}, wires=wires, assets=assets, **binding
        )

    first_wire = next(iter(wires))
    gzip_bytes, etag = wires[first_wire]
    altered_wires = dict(wires)
    altered_wires[first_wire] = (gzip_bytes + b"x", etag)
    with pytest.raises(EditionReopenFailed):
        verify_edition_payload(
            manifest=manifest,
            plans={"a4": plan},
            wires=altered_wires,
            assets=assets,
            **binding,
        )

    altered_manifest = deepcopy(manifest)
    plan_part = next(part for part in altered_manifest["parts"] if part["role"] == "plan")
    plan_part["digest"] = "sha256:" + "0" * 64
    altered_manifest["manifest_digest"] = compute_manifest_digest(altered_manifest)
    with pytest.raises(EditionReopenFailed):
        verify_edition_payload(
            manifest=altered_manifest, plans={"a4": plan}, wires=wires, assets=assets, **binding
        )

    font_path = next(iter(assets))
    altered_assets = dict(assets)
    altered_assets[font_path] = BackupAsset(path=font_path, sha256="1" * 64, bytes=1)
    with pytest.raises(EditionReopenFailed):
        verify_edition_payload(
            manifest=manifest,
            plans={"a4": plan},
            wires=wires,
            assets=altered_assets,
            **binding,
        )

    restored = verify_edition_payload(
        manifest=manifest, plans={"a4": plan}, wires=wires, assets=assets, **binding
    )
    assert restored == reopened
    wrong_edition = deepcopy(manifest)
    wrong_edition["edition"]["id"] = str(uuid.uuid4())
    wrong_edition["manifest_digest"] = compute_manifest_digest(wrong_edition)
    with pytest.raises(EditionReopenFailed):
        verify_edition_payload(
            manifest=wrong_edition, plans={"a4": plan}, wires=wires, assets=assets, **binding
        )
    wrong_paper = deepcopy(manifest)
    wrong_paper["edition"]["paper_id"] = str(uuid.uuid4())
    wrong_paper["manifest_digest"] = compute_manifest_digest(wrong_paper)
    with pytest.raises(EditionReopenFailed):
        verify_edition_payload(
            manifest=wrong_paper, plans={"a4": plan}, wires=wires, assets=assets, **binding
        )


def test_backup_snapshots_pinned_assets_and_verify_rejects_asset_tamper(tmp_path: Path) -> None:
    runner = FakeRunner()
    settings = make_settings(tmp_path)
    result = run_backup(settings, runner)
    assert result.manifest.asset_dir is not None
    assert result.manifest.assets
    paths = {asset.path for asset in result.manifest.assets}
    assert "frontend/src/lib/curated/curated-fonts.css" in paths
    assert any(path.endswith("newsreader-400-opsz16.woff2") for path in paths)
    assert all(".env" not in path for path in paths)
    raw = result.manifest_path.read_text()
    for forbidden in (KEY, PASSWORD, ITEM_SENTINEL):
        assert forbidden not in raw

    asset = result.manifest.assets[0]
    asset_path = result.manifest_path.parent / result.manifest.asset_dir / asset.path
    verify_backup(result.manifest_path, settings, expected_code_sha=CODE_SHA, runner=runner)
    original = asset_path.read_bytes()
    asset_path.write_bytes(b"tampered")
    with pytest.raises(AssetChecksumMismatch):
        verify_backup(result.manifest_path, settings, expected_code_sha=CODE_SHA, runner=runner)
    asset_path.write_bytes(original)
    verify_backup(result.manifest_path, settings, expected_code_sha=CODE_SHA, runner=runner)
    asset_path.unlink()
    with pytest.raises(AssetMissing):
        verify_backup(result.manifest_path, settings, expected_code_sha=CODE_SHA, runner=runner)
    asset_path.write_bytes(original)

    manifest_text = result.manifest_path.read_text()
    data = json.loads(manifest_text)
    data["assets"][0]["path"] = "../escape.css"
    result.manifest_path.write_text(json.dumps(data))
    with pytest.raises(ManifestInvalid):
        verify_backup(result.manifest_path, settings, expected_code_sha=CODE_SHA, runner=runner)
    result.manifest_path.write_text(manifest_text)
    verify_backup(result.manifest_path, settings, expected_code_sha=CODE_SHA, runner=runner)


def test_restore_materializes_assets_into_disposable_target_and_refuses_tamper(
    tmp_path: Path,
) -> None:
    runner = FakeRunner()
    settings = make_settings(tmp_path)
    result = run_backup(settings, runner)
    runner.calls.clear()
    scratch = "postgresql://dailytea:s3cret-pw@localhost:5432/tdt_restore_drill"
    asset_target = tmp_path / "restored_assets"
    assert result.manifest.asset_dir is not None

    asset = result.manifest.assets[0]
    asset_path = result.manifest_path.parent / result.manifest.asset_dir / asset.path
    original = asset_path.read_bytes()
    asset_path.write_bytes(b"tampered")
    with pytest.raises(AssetChecksumMismatch):
        restore_drill(
            result.manifest_path,
            settings,
            scratch_url=scratch,
            expected_code_sha=CODE_SHA,
            runner=runner,
            readback=fake_readback(7),
            asset_target=asset_target,
        )
    assert runner.calls == []
    assert not asset_target.exists()
    asset_path.write_bytes(original)

    restored = restore_drill(
        result.manifest_path,
        settings,
        scratch_url=scratch,
        expected_code_sha=CODE_SHA,
        runner=runner,
        readback=fake_readback(7),
        asset_target=asset_target,
    )
    assert restored.assets_verified == len(result.manifest.assets)
    assert restored.restored_assets == asset_target
    for record in result.manifest.assets:
        assert (asset_target / record.path).is_file()
        assert file_sha256(asset_target / record.path) == record.sha256
    assert restored.elapsed_seconds >= 0

    with pytest.raises(BackupRefused):
        restore_drill(
            result.manifest_path,
            settings,
            scratch_url=scratch,
            expected_code_sha=CODE_SHA,
            runner=runner,
            readback=fake_readback(7),
            asset_target=asset_target,
        )
