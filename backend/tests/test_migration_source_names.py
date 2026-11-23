"""The source-names migration (ADR-0095 §3, §7) on a disposable database.

Three properties must hold on a database nobody has used:

- the upgrade backfills `stated_name` from each source's **newest** stored
  version whose `payload.source_name` is non-empty, and leaves a source that
  states nothing `NULL` — no name is derived from the label;
- the CHECKs refuse an empty name and a 61-character alias, and a 60-character
  alias passes;
- the downgrade removes both columns and both constraints.
"""

from __future__ import annotations

import uuid
from collections.abc import Iterator

import pytest
from sqlalchemy import create_engine, text
from sqlalchemy.engine import URL
from sqlalchemy.exc import IntegrityError

from tests.db_server import migrate, scratch_database

pytestmark = pytest.mark.slow

BEFORE = "000000000022"

INSERT_USER = text(
    "INSERT INTO users (username, password_hash, role) VALUES (:u, 'x', 'user') RETURNING id"
)


def insert_source(connection: object, user_id: uuid.UUID, name: str) -> uuid.UUID:
    return connection.execute(  # type: ignore[attr-defined]
        text(
            "INSERT INTO sources (user_id, plugin_id, name, config, config_hash)"
            " VALUES (:u, 'test', :name, '{}'::jsonb, :hash) RETURNING id"
        ),
        {"u": user_id, "name": name, "hash": uuid.uuid4().hex},
    ).scalar_one()


def insert_version(
    connection: object,
    *,
    user_id: uuid.UUID,
    source_id: uuid.UUID,
    external_id: str,
    payload: str,
    fetched_at: str,
) -> None:
    item_id = connection.execute(  # type: ignore[attr-defined]
        text(
            "INSERT INTO items (source_id, external_id, user_id) VALUES (:s, :e, :u) RETURNING id"
        ),
        {"s": source_id, "e": external_id, "u": user_id},
    ).scalar_one()
    connection.execute(  # type: ignore[attr-defined]
        text(
            "INSERT INTO item_versions"
            " (item_id, type, schema_version, payload, content_hash, content_hash_version,"
            "  fetched_at, user_id)"
            " VALUES (:i, 'article', 1, CAST(:p AS jsonb), '\\x00'::bytea, 1,"
            "  CAST(:at AS timestamptz), :u)"
        ),
        {"i": item_id, "p": payload, "at": fetched_at, "u": user_id},
    )


@pytest.fixture()
def migration_database() -> Iterator[URL]:
    with scratch_database(f"tdt_names_{uuid.uuid4().hex}") as url:
        yield url


def columns(engine: object, table: str) -> list[str]:
    with engine.connect() as connection:  # type: ignore[attr-defined]
        rows = connection.execute(
            text(
                "SELECT column_name FROM information_schema.columns"
                " WHERE table_schema = 'public' AND table_name = :t ORDER BY ordinal_position"
            ),
            {"t": table},
        )
        return [row[0] for row in rows]


def test_the_backfill_keeps_the_newest_stated_name_and_invents_nothing(
    migration_database: URL,
) -> None:
    url = migration_database
    assert migrate(url, "upgrade", BEFORE).returncode == 0
    engine = create_engine(url)
    with engine.begin() as connection:
        user_id = connection.execute(INSERT_USER, {"u": f"u{uuid.uuid4().hex[:12]}"}).scalar_one()
        stated = insert_source(connection, user_id, name="theverge")
        label_only = insert_source(connection, user_id, name="youtube_bbcnews")
        insert_version(
            connection,
            user_id=user_id,
            source_id=stated,
            external_id="old",
            payload='{"source_name": "The Verge (old)"}',
            fetched_at="2026-11-01T09:00:00Z",
        )
        insert_version(
            connection,
            user_id=user_id,
            source_id=stated,
            external_id="new",
            payload='{"source_name": "  The Verge  "}',
            fetched_at="2026-11-20T09:00:00Z",
        )
        insert_version(
            connection,
            user_id=user_id,
            source_id=label_only,
            external_id="label",
            payload='{"body": [{"kind": "paragraph", "text": "No name stated."}]}',
            fetched_at="2026-11-20T09:00:00Z",
        )

    assert migrate(url, "upgrade", "head").returncode == 0
    with engine.connect() as connection:
        rows = connection.execute(
            text("SELECT id, stated_name, display_alias FROM sources ORDER BY name")
        ).all()
    engine.dispose()

    assert {row[0]: (row[1], row[2]) for row in rows} == {
        stated: ("The Verge", None),
        label_only: (None, None),
    }, "the label-only source must stay NULL, and the newest stated name must win"


def test_the_checks_refuse_an_empty_name_and_an_over_long_alias(
    migration_database: URL,
) -> None:
    url = migration_database
    assert migrate(url, "upgrade", "head").returncode == 0
    engine = create_engine(url)
    with engine.begin() as connection:
        user_id = connection.execute(INSERT_USER, {"u": f"u{uuid.uuid4().hex[:12]}"}).scalar_one()
        source_id = insert_source(connection, user_id, name="example")

    set_alias = text("UPDATE sources SET display_alias = :a WHERE id = :id")
    set_stated = text("UPDATE sources SET stated_name = :n WHERE id = :id")

    for bad in ("", "   "):
        with pytest.raises(IntegrityError), engine.begin() as connection:
            connection.execute(set_stated, {"n": bad, "id": source_id})
    with pytest.raises(IntegrityError), engine.begin() as connection:
        connection.execute(set_alias, {"a": "x" * 61, "id": source_id})

    with engine.begin() as connection:
        connection.execute(set_alias, {"a": "x" * 60, "id": source_id})
    with engine.connect() as connection:
        assert connection.execute(
            text("SELECT length(display_alias), stated_name FROM sources WHERE id = :id"),
            {"id": source_id},
        ).one() == (60, None)
    engine.dispose()


def test_the_downgrade_removes_the_columns(migration_database: URL) -> None:
    url = migration_database
    assert migrate(url, "upgrade", "head").returncode == 0
    engine = create_engine(url)
    assert {"stated_name", "display_alias"} <= set(columns(engine, "sources"))

    assert migrate(url, "downgrade", BEFORE).returncode == 0
    assert not {"stated_name", "display_alias"} & set(columns(engine, "sources"))
    engine.dispose()
