"""The test database must prove it is at this checkout's Alembic head.

A local test database silently drifting from head (observed: a local
`dailytea_test` at revision 048 while the code head was 041) wastes debugging
time and can mask real failures: tests then exercise a schema this checkout
never migrated to. These tests pin the guard in `tests/db_server.py` — the
pure drift logic (no database needed), the `db_url()` wiring that covers the
pre-existing `TEST_DATABASE_URL` path, the freshly-provisioned worker
database path, and (marked `slow`) one real scratch database end to end.
"""

from __future__ import annotations

import uuid

import pytest
from _pytest.outcomes import Exit
from sqlalchemy.engine import make_url

import tests.db_server as db_server
from tests.db_server import (
    TestDatabaseDriftError,
    check_revision_at_head,
    create_database,
    describe_drift,
    drop_database,
    require_database_at_head,
    sync_test_url_or_none,
)

HEAD = "000000000041"
BEHIND = "000000000040"
AHEAD = "000000000048"
PASSWORD_URL = make_url(f"postgresql+psycopg://u:{AHEAD}-secret@localhost:5432/dailytea_test")
REPO_ROOT_COMMAND = 'DATABASE_URL="$TEST_DATABASE_URL" DATABASE_DIRECT_URL="$TEST_DATABASE_URL"'


# --- Pure drift logic: behind, ahead, never migrated, at head ----------------


def test_a_database_behind_head_names_the_upgrade_command() -> None:
    message = describe_drift(
        PASSWORD_URL, BEHIND, heads=(HEAD,), known_revisions=frozenset({BEHIND, HEAD})
    )

    assert message is not None
    assert BEHIND in message
    assert HEAD in message
    assert "upgrade head" in message
    assert REPO_ROOT_COMMAND in message
    # The remedy is runnable from the repo root with the env var this repo uses.
    assert "alembic" in message


def test_a_database_ahead_of_this_checkout_is_not_told_to_upgrade() -> None:
    # The observed failure: the local database knew revisions this checkout
    # does not have. `alembic upgrade head` cannot fix that; say so, and say
    # what can (matching code, or a freshly migrated disposable database).
    message = describe_drift(
        PASSWORD_URL, AHEAD, heads=(HEAD,), known_revisions=frozenset({BEHIND, HEAD})
    )

    assert message is not None
    assert AHEAD in message
    assert HEAD in message
    assert "ahead" in message
    assert "cannot fix" in message  # upgrading cannot move a database backwards
    assert "fresh" in message


def test_a_never_migrated_database_is_told_to_migrate() -> None:
    message = describe_drift(PASSWORD_URL, None, heads=(HEAD,), known_revisions=frozenset({HEAD}))

    assert message is not None
    assert HEAD in message
    assert "upgrade head" in message


def test_a_database_at_head_has_no_drift() -> None:
    assert (
        describe_drift(PASSWORD_URL, HEAD, heads=(HEAD,), known_revisions=frozenset({HEAD})) is None
    )


def test_drift_messages_never_leak_the_database_password() -> None:
    for actual in (BEHIND, AHEAD, None):
        message = describe_drift(
            PASSWORD_URL, actual, heads=(HEAD,), known_revisions=frozenset({BEHIND, HEAD})
        )
        assert message is not None
        assert AHEAD + "-secret" not in message
        assert "dailytea_test" in message  # the database is named, its secret is not


def test_multiple_code_heads_are_themselves_drift() -> None:
    with pytest.raises(TestDatabaseDriftError, match="multiple Alembic heads"):
        check_revision_at_head(
            PASSWORD_URL, HEAD, heads=(HEAD, BEHIND), known_revisions=frozenset({HEAD, BEHIND})
        )


def test_check_revision_at_head_raises_with_the_actionable_message() -> None:
    with pytest.raises(TestDatabaseDriftError, match=BEHIND):
        check_revision_at_head(
            PASSWORD_URL, BEHIND, heads=(HEAD,), known_revisions=frozenset({BEHIND, HEAD})
        )


# --- Wiring: the pre-existing TEST_DATABASE_URL path (via db_url) ------------


@pytest.fixture()
def fake_test_url(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv(
        "TEST_DATABASE_URL", "postgresql+psycopg://u:pw@localhost:5432/dailytea_test"
    )
    monkeypatch.setattr(db_server, "_head_verdicts", {})


def test_db_url_fails_fast_when_the_configured_database_has_drifted(
    fake_test_url: None, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setattr(db_server, "database_revision", lambda url: AHEAD)
    with pytest.raises(TestDatabaseDriftError, match=AHEAD):
        db_server.db_url()


def test_db_url_passes_the_url_through_when_at_head(
    fake_test_url: None, monkeypatch: pytest.MonkeyPatch
) -> None:
    calls = 0

    def at_head(url: object) -> str:
        nonlocal calls
        calls += 1
        return db_server.code_head()

    monkeypatch.setattr(db_server, "database_revision", at_head)
    first = db_server.db_url()
    second = db_server.db_url()
    assert first == second
    # Verified once per process: the happy path costs one SELECT per session,
    # not one per test that asks for settings.
    assert calls == 1


# --- Wiring: the freshly provisioned worker/template path --------------------


class _Completed:
    returncode = 0
    stderr = ""


def _stub_provision(monkeypatch: pytest.MonkeyPatch, revision: str) -> dict[str, bool]:
    dropped: dict[str, bool] = {}
    server = make_url("postgresql+psycopg://u:pw@localhost:5432/dailytea_test")
    monkeypatch.setattr(db_server, "sync_test_url_or_none", lambda: server)
    monkeypatch.setattr(db_server, "create_database", lambda *a, **kw: None)
    monkeypatch.setattr(db_server, "migrate", lambda *a, **kw: _Completed())
    monkeypatch.setattr(db_server, "schema_version", lambda url: revision)
    monkeypatch.setattr(
        db_server,
        "drop_database",
        lambda srv, name: dropped.__setitem__(name, True),
    )
    return dropped


def test_a_worker_database_not_at_head_after_migrating_is_rejected(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    dropped = _stub_provision(monkeypatch, BEHIND)

    with pytest.raises(Exit):
        db_server.provision_worker_database("gw0", lambda reason: None)
    # The half-migrated database is dropped, never handed to tests.
    assert dropped


def test_a_worker_database_at_head_after_migrating_is_returned(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    dropped = _stub_provision(monkeypatch, db_server.code_head())

    provisioned = db_server.provision_worker_database("gw0", lambda reason: None)
    assert provisioned is not None
    assert not dropped


def test_require_database_at_head_uses_one_check_per_database(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    calls = 0

    def revision(url: object) -> str:
        nonlocal calls
        calls += 1
        return db_server.code_head()

    monkeypatch.setattr(db_server, "database_revision", revision)
    monkeypatch.setattr(db_server, "_head_verdicts", {})
    url = make_url("postgresql+psycopg://u:pw@localhost:5432/some_db")
    assert require_database_at_head(url) == db_server.code_head()
    assert require_database_at_head(url) == db_server.code_head()
    assert calls == 1


# --- Real database: empty scratch drifts, migrated scratch passes ------------


@pytest.mark.slow
def test_a_real_scratch_database_drifts_until_migrated_to_head() -> None:
    server = sync_test_url_or_none()
    if server is None or not db_server.is_local(server):
        pytest.skip("needs a local TEST_DATABASE_URL server")
    name = f"tdt_head_guard_{uuid.uuid4().hex}"
    create_database(server, name)
    url = server.set(database=name)
    try:
        with pytest.raises(TestDatabaseDriftError, match="upgrade head"):
            require_database_at_head(url)
        migrated = db_server.migrate(url, "upgrade", "head")
        assert migrated.returncode == 0, migrated.stderr
        assert require_database_at_head(url) == db_server.code_head()
    finally:
        drop_database(server, name)
