"""The schema-doc gate is DB-backed and fail-closed: stale/absent/wrong DB never reads green."""

from __future__ import annotations

import sys
import uuid
from collections.abc import Callable
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[2]
for _path in (ROOT, ROOT / "scripts"):
    if str(_path) not in sys.path:
        sys.path.insert(0, str(_path))

import derive_gate  # noqa: E402  # pyrefly: ignore[missing-import]
from tools import schema_doc  # noqa: E402

from tests.db_server import migrate, scratch_database  # noqa: E402
from tests.db_urls import dsn, is_local, sync_test_url  # noqa: E402

SECRETS = "schema-doc-test-only-key-32-bytes"


def _stale_copy(tmp_path: Path) -> Path:
    original = (ROOT / "docs" / "schema.md").read_text(encoding="utf-8")
    stale = tmp_path / "schema.md"
    stale.write_text(
        original.replace("CREATE TABLE users (", "CREATE TABLE users ( -- stale", 1),
        encoding="utf-8",
    )
    return stale


def _freshness(record_property: Callable[[str, object], None], code: int, detail: str) -> str:
    state, rendered = schema_doc.freshness_disposition(
        code, detail, integration=derive_gate.integration_mode()
    )
    if state == "deferred":
        record_property("schema_doc_freshness", "DEFERRED/UNKNOWN:deferred_to_integration_wave")
        print(rendered)
    return state


@pytest.mark.slow
def test_fresh_migrated_database_is_up_to_date_and_stale_doc_refuses_exit_1(
    tmp_path: Path, record_property: Callable[[str, object], None]
) -> None:
    with scratch_database(f"tdt_schema_doc_{uuid.uuid4().hex}") as url:
        migrated = migrate(url, "upgrade", "head")
        assert migrated.returncode == 0, migrated.stderr
        raw = url.render_as_string(hide_password=False)
        code, detail = schema_doc.run(ROOT, check=True, url=raw)
        state = _freshness(record_property, code, detail)
        if derive_gate.integration_mode():
            assert (code, detail) == (0, "[schema-doc] up to date")
        else:
            assert state in ("fresh", "deferred"), (code, detail)
            if state == "deferred":
                assert code == 1 and "is stale" in detail
        stale = _stale_copy(tmp_path)
        code, detail = schema_doc.run(ROOT, check=True, url=raw, doc=stale)
        assert code == 1 and "is stale" in detail
        original = (ROOT / "docs" / "schema.md").read_text(encoding="utf-8")
        code, detail = schema_doc.run(ROOT, check=False, url=raw, doc=stale)
        assert code == 0 and "regenerated" in detail
        if state == "fresh":
            assert stale.read_text(encoding="utf-8") == original
        else:
            code, detail = schema_doc.run(ROOT, check=True, url=raw, doc=stale)
            assert (code, detail) == (0, "[schema-doc] up to date")


@pytest.mark.slow
def test_unmigrated_database_is_not_measured(tmp_path: Path) -> None:
    with scratch_database(f"tdt_schema_doc_{uuid.uuid4().hex}") as url:
        code, detail = schema_doc.run(
            ROOT, check=True, url=url.render_as_string(hide_password=False)
        )
        assert code == 2
        assert "NOT MEASURED" in detail and "no Alembic revision" in detail


@pytest.mark.slow
def test_fresh_db_gate_creates_migrates_and_drops_a_disposable_database(
    monkeypatch: pytest.MonkeyPatch, record_property: Callable[[str, object], None]
) -> None:
    server = sync_test_url()
    if not is_local(server):
        pytest.skip("database creation is restricted to local PostgreSQL")
    admin = dsn(server.set(database="postgres"))
    monkeypatch.setenv("DATABASE_URL", admin)
    monkeypatch.setenv("DATABASE_DIRECT_URL", admin)
    monkeypatch.setenv("SECRETS_KEY", SECRETS)
    code, detail = schema_doc.run(ROOT, check=True, fresh=True)
    state = _freshness(record_property, code, detail)
    if derive_gate.integration_mode():
        assert (code, detail) == (0, "[schema-doc] up to date")
    else:
        assert state in ("fresh", "deferred"), (code, detail)
        if state == "deferred":
            assert code == 1 and "is stale" in detail


def test_unreachable_database_refuses_not_measured(monkeypatch: pytest.MonkeyPatch) -> None:
    bad = "postgresql+psycopg://u:p@127.0.0.1:1/none"
    monkeypatch.setenv("DATABASE_URL", bad)
    monkeypatch.setenv("DATABASE_DIRECT_URL", bad)
    monkeypatch.setenv("SECRETS_KEY", SECRETS)
    code, detail = schema_doc.run(ROOT, check=True, fresh=True)
    assert code == 2 and "NOT MEASURED" in detail
    code, detail = schema_doc.run(ROOT, check=True, url=bad)
    assert code == 2 and "no database reachable" in detail
