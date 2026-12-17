"""Migration 0043: the legacy composer's columns and stored editions are deleted.

Owner decision (16 Dec, ADR-0088 amendment 38): drop `profiles.composer` (+ CHECK) and
`profiles.layout`; drop the legacy-only edition columns (`editions.composer_reasons`,
`editions.layout_schema`); delete every stored edition not produced by the current curated
composer (`composer_version` = `curated/<SCHEMA_VERSION>`) with its `edition_page_plans`,
`edition_items` and `edition_cuts` rows. `item_versions` are source content and stay.

What this proves on a real Postgres, seeded at the parent revision 0042:

* a legacy edition and a curated-v1 edition are gone with their children;
* a current-curated edition survives with its payload byte-identical;
* `item_versions` count is unchanged;
* the dropped columns are gone and the curated-owned edition columns stay.

The migration is forward-only by design: the deleted rows are **irreversible**, so its
downgrade only restores the dropped columns (empty) and never invents old rows back.
"""

from __future__ import annotations

import uuid

import pytest
from sqlalchemy import create_engine, text
from sqlalchemy.engine import URL

from tests.db_server import migrate, migration_database, migration_schema_templates

__all__ = ["migration_database", "migration_schema_templates"]  # imported fixtures

pytestmark = pytest.mark.slow

BEFORE = "000000000042"  # parent revision; 0043 is its child

USER = text(
    "INSERT INTO users (username, password_hash, role) VALUES (:u, 'x', 'user') RETURNING id"
)
PROFILE = text(
    "INSERT INTO profiles (user_id, name, schedule, layout)"
    " VALUES (:u, 'Test paper', '{\"schema\": 1}'::jsonb, '{\"schema\": 3}'::jsonb)"
    " RETURNING id"
)
SOURCE = text(
    "INSERT INTO sources (user_id, plugin_id, name, config_hash)"
    " VALUES (:u, 'rss', 'alpha', :h) RETURNING id"
)
ITEM = text("INSERT INTO items (user_id, source_id, external_id) VALUES (:u, :s, :e) RETURNING id")
VERSION = text(
    "INSERT INTO item_versions"
    " (user_id, item_id, type, schema_version, title, url, payload, content_hash,"
    "  content_hash_version, revision)"
    " VALUES (:u, :i, 'article', 1, :t, 'https://example.test/one',"
    "  CAST(:payload AS jsonb), '\\x00'::bytea, 1, 1) RETURNING id"
)
EDITION = text(
    "INSERT INTO editions"
    " (user_id, profile_id, number, local_date, composed_at, trigger, status,"
    "  frozen_layout, frozen_sources, composer_version, cut_window_count, cut_seen_count,"
    "  created_at, page_count, composer_plan, composer_reasons)"
    " VALUES (:u, :p, :n, '2026-12-16', now(), 'manual', 'ready',"
    "  CAST(:fl AS jsonb), '{}'::jsonb, :v, 0, 0, now(), 1,"
    "  CAST(:cp AS jsonb), CAST(:cr AS jsonb))"
    " RETURNING id"
)
PAGE_PLAN = text(
    "INSERT INTO edition_page_plans"
    " (edition_id, user_id, frame_id, schema_version, page_plan)"
    " VALUES (:e, :u, 'a4', :s, CAST(:plan AS jsonb))"
)
EDITION_ITEM = text(
    "INSERT INTO edition_items"
    " (edition_id, user_id, section_key, position, item_version_id, display, reasons)"
    " VALUES (:e, :u, 'read', 0, :v, CAST(:display AS jsonb),"
    "  CAST(:reasons AS jsonb))"
)
EDITION_CUT = text(
    "INSERT INTO edition_cuts (edition_id, user_id, section_key, reasons)"
    ' VALUES (:e, :u, \'read\', \'[{"kind": "limit", "code": "cut", "params": {}}]\'::jsonb)'
)
REASON = '[{"kind": "composer", "code": "fell-back", "params": {}}]'


def _seed(engine: object) -> dict[str, uuid.UUID]:
    """Seed a legacy, a curated-v1 and a current-curated edition at 0042."""
    import json

    ids: dict[str, uuid.UUID] = {}
    with engine.connect() as connection:  # type: ignore[attr-defined]
        tx = connection.begin()
        uid = connection.execute(USER, {"u": f"u{uuid.uuid4().hex[:12]}"}).scalar_one()
        pid = connection.execute(PROFILE, {"u": uid}).scalar_one()
        sid = connection.execute(SOURCE, {"u": uid, "h": f"h-{uuid.uuid4().hex}"}).scalar_one()
        iid = connection.execute(
            ITEM, {"u": uid, "s": sid, "e": f"e-{uuid.uuid4().hex[:8]}"}
        ).scalar_one()
        vid = connection.execute(
            VERSION, {"u": uid, "i": iid, "t": "One", "payload": json.dumps({"title": "One"})}
        ).scalar_one()
        legacy = connection.execute(
            EDITION,
            {
                "u": uid,
                "p": pid,
                "n": 1,
                "fl": json.dumps({"schema": 3, "sections": [{"key": "read"}]}),
                "v": "4",
                "cp": "null",
                "cr": REASON,
            },
        ).scalar_one()
        curated_v1 = connection.execute(
            EDITION,
            {
                "u": uid,
                "p": pid,
                "n": 2,
                "fl": json.dumps({"engine": "curated"}),
                "v": "curated/1",
                "cp": json.dumps({"editorial": {"schema_version": "1"}}),
                "cr": "null",
            },
        ).scalar_one()
        current = connection.execute(
            EDITION,
            {
                "u": uid,
                "p": pid,
                "n": 3,
                "fl": json.dumps({"engine": "curated", "style": {"name": "magazine"}}),
                "v": "curated/13",
                "cp": json.dumps({"editorial": {"schema_version": "13"}}),
                "cr": "null",
            },
        ).scalar_one()
        for edition, plan in (
            (legacy, None),
            (curated_v1, {"schema_version": 1, "pages": []}),
            (current, {"schema_version": 13, "pages": [{"n": 1}]}),
        ):
            if plan is not None:
                connection.execute(
                    PAGE_PLAN,
                    {"e": edition, "u": uid, "s": plan["schema_version"], "plan": json.dumps(plan)},
                )
            connection.execute(
                EDITION_ITEM,
                {
                    "e": edition,
                    "u": uid,
                    "v": vid,
                    "display": json.dumps({} if edition != legacy else {"summary": "brief"}),
                    "reasons": json.dumps(
                        [{"kind": "limit", "code": "printed", "params": {"section": "read"}}]
                    ),
                },
            )
        connection.execute(EDITION_CUT, {"e": legacy, "u": uid})
        tx.commit()
    ids.update(user=uid, profile=pid, version=vid, legacy=legacy, v1=curated_v1, current=current)
    return ids


def _payload(engine: object, edition: uuid.UUID) -> dict[str, object]:
    """The surviving edition's bytes and its children, read as sorted JSON text."""
    with engine.connect() as connection:  # type: ignore[attr-defined]
        row = (
            connection.execute(
                text(
                    "SELECT frozen_layout::text AS frozen_layout,"
                    " frozen_sources::text AS frozen_sources, composer_version,"
                    " composer_plan::text AS composer_plan, notes::text AS notes,"
                    " page_count, cut_window_count, cut_seen_count"
                    " FROM editions WHERE id = :e"
                ),
                {"e": edition},
            )
            .mappings()
            .one()
        )
        plans = (
            connection.execute(
                text(
                    "SELECT frame_id, schema_version, page_plan::text AS page_plan"
                    " FROM edition_page_plans WHERE edition_id = :e ORDER BY frame_id"
                ),
                {"e": edition},
            )
            .mappings()
            .all()
        )
        items = (
            connection.execute(
                text(
                    "SELECT section_key, position, item_version_id, display::text AS display,"
                    " reasons::text AS reasons FROM edition_items WHERE edition_id = :e"
                    " ORDER BY section_key, position"
                ),
                {"e": edition},
            )
            .mappings()
            .all()
        )
    return {
        "edition": dict(row),
        "plans": [dict(r) for r in plans],
        "items": [dict(r) for r in items],
    }


def _columns(engine: object, table: str) -> set[str]:
    with engine.connect() as connection:  # type: ignore[attr-defined]
        rows = connection.execute(
            text(
                "SELECT column_name FROM information_schema.columns"
                " WHERE table_schema = 'public' AND table_name = :t"
            ),
            {"t": table},
        ).all()
    return {row[0] for row in rows}


_COUNT = {
    "item_versions": text("SELECT count(*) FROM item_versions"),
    "edition_page_plans": text("SELECT count(*) FROM edition_page_plans"),
    "edition_items": text("SELECT count(*) FROM edition_items"),
    "edition_cuts": text("SELECT count(*) FROM edition_cuts"),
}


def _count(engine: object, table: str) -> int:
    with engine.connect() as connection:  # type: ignore[attr-defined]
        return int(connection.execute(_COUNT[table]).scalar_one())


@pytest.mark.parametrize("migration_database", [BEFORE], indirect=True)
def test_0043_deletes_old_editions_and_columns_and_keeps_the_current_payload(
    migration_database: URL,
) -> None:
    engine = create_engine(migration_database)
    ids = _seed(engine)
    before = _payload(engine, ids["current"])
    versions_before = _count(engine, "item_versions")

    upgraded = migrate(migration_database, "upgrade", "head")
    assert upgraded.returncode == 0, upgraded.stderr

    with engine.connect() as connection:
        remaining = [
            row[0]
            for row in connection.execute(text("SELECT id FROM editions ORDER BY number")).all()
        ]
    assert remaining == [ids["current"]], "legacy and curated-v1 editions are gone"
    assert _payload(engine, ids["current"]) == before, "the current edition is byte-identical"
    assert _count(engine, "edition_page_plans") == 1
    assert _count(engine, "edition_items") == 1
    assert _count(engine, "edition_cuts") == 0
    assert _count(engine, "item_versions") == versions_before, "source content is untouched"

    profile_columns = _columns(engine, "profiles")
    assert not {"composer", "layout", "layout_schema"} & profile_columns
    with engine.connect() as connection:
        checks = connection.execute(
            text("SELECT count(*) FROM pg_constraint WHERE conname = 'profiles_composer_known'")
        ).scalar_one()
    assert checks == 0, "the composer CHECK goes with its column"
    edition_columns = _columns(engine, "editions")
    assert not {"composer_reasons", "layout_schema"} & edition_columns
    assert {"frozen_layout", "composer_plan", "composer_version"} <= edition_columns, (
        "the curated composer owns these three and they stay"
    )


def test_the_migration_names_the_version_the_code_composes_today() -> None:
    """The DELETE predicate is pinned to the code's current version, not a guessed string."""
    import importlib.util
    from pathlib import Path

    from app.services import composer_record

    path = (
        Path(__file__).resolve().parents[1]
        / "migrations"
        / "versions"
        / "20261216_1800_0043_legacy_engine_drop.py"
    )
    spec = importlib.util.spec_from_file_location("migration_0043", path)
    assert spec is not None and spec.loader is not None
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    assert module.CURRENT_CURATED_VERSION == composer_record.CURRENT_VERSION
