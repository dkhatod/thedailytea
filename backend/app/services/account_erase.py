from __future__ import annotations

import uuid
from collections.abc import Sequence
from datetime import datetime
from pathlib import Path
from typing import Any

from sqlalchemy import Connection, column, func, select, table, text
from sqlalchemy.ext.asyncio import AsyncSession

from app.repositories.base import rowcount
from app.services.erasure_log import record_tombstone

BACKUP_EXPIRY_DISCLOSURE = (
    "Erase removes the account's owned papers, editions and reading rows from the "
    "live database and the user's avatar; the erasure is recorded in a durable "
    "tombstone log outside backups and re-applied on any restore before serving; "
    "backups written before the erase expire under the configured backup retention "
    "window (default 30 days), and new backups exclude erased data."
)

ERASE_ORDER: tuple[tuple[str, str], ...] = (
    ("note_aside_marks", "DELETE FROM note_aside_marks WHERE user_id = ANY(:ids)"),
    ("note_marks", "DELETE FROM note_marks WHERE user_id = ANY(:ids)"),
    ("note_sources", "DELETE FROM note_sources WHERE user_id = ANY(:ids)"),
    ("notes", "DELETE FROM notes WHERE user_id = ANY(:ids)"),
    ("item_highlights", "DELETE FROM item_highlights WHERE user_id = ANY(:ids)"),
    ("item_reads", "DELETE FROM item_reads WHERE user_id = ANY(:ids)"),
    ("read_clearings", "DELETE FROM read_clearings WHERE user_id = ANY(:ids)"),
    (
        "qualification_matches",
        "DELETE FROM qualification_matches WHERE user_id = ANY(:ids)",
    ),
    ("qualifications", "DELETE FROM qualifications WHERE user_id = ANY(:ids)"),
    ("publication_requests", "DELETE FROM publication_requests WHERE user_id = ANY(:ids)"),
    ("edition_cuts", "DELETE FROM edition_cuts WHERE user_id = ANY(:ids)"),
    ("edition_items", "DELETE FROM edition_items WHERE user_id = ANY(:ids)"),
    ("edition_page_plans", "DELETE FROM edition_page_plans WHERE user_id = ANY(:ids)"),
    ("edition_plan_wire", "DELETE FROM edition_plan_wire WHERE user_id = ANY(:ids)"),
    ("edition_pictures", "DELETE FROM edition_pictures WHERE user_id = ANY(:ids)"),
    ("editions", "DELETE FROM editions WHERE user_id = ANY(:ids)"),
    ("paper_sources", "DELETE FROM paper_sources WHERE user_id = ANY(:ids)"),
    ("paper_sections", "DELETE FROM paper_sections WHERE user_id = ANY(:ids)"),
    ("papers", "DELETE FROM papers WHERE user_id = ANY(:ids)"),
    ("source_state", "DELETE FROM source_state WHERE user_id = ANY(:ids)"),
    ("source_runs", "DELETE FROM source_runs WHERE user_id = ANY(:ids)"),
    ("recipes", "DELETE FROM recipes WHERE user_id = ANY(:ids)"),
    ("connection_states", "DELETE FROM connection_states WHERE user_id = ANY(:ids)"),
    ("connections", "DELETE FROM connections WHERE user_id = ANY(:ids)"),
    ("item_versions", "DELETE FROM item_versions WHERE user_id = ANY(:ids)"),
    ("items", "DELETE FROM items WHERE user_id = ANY(:ids)"),
    ("sources", "DELETE FROM sources WHERE user_id = ANY(:ids)"),
    ("job_requests", "DELETE FROM job_requests WHERE user_id = ANY(:ids)"),
    ("jobs", "DELETE FROM jobs WHERE user_id = ANY(:ids)"),
    ("appearance_prefs", "DELETE FROM appearance_prefs WHERE user_id = ANY(:ids)"),
    ("weather_prefs", "DELETE FROM weather_prefs WHERE user_id = ANY(:ids)"),
    ("music_follows", "DELETE FROM music_follows WHERE user_id = ANY(:ids)"),
    ("reader_prefs", "DELETE FROM reader_prefs WHERE user_id = ANY(:ids)"),
    ("notebook_prefs", "DELETE FROM notebook_prefs WHERE user_id = ANY(:ids)"),
    ("sessions", "DELETE FROM sessions WHERE user_id = ANY(:ids)"),
    ("users", "DELETE FROM users WHERE id = ANY(:ids)"),
)


async def erase_owned_rows(
    session: AsyncSession, *, user_ids: Sequence[uuid.UUID]
) -> dict[str, int]:
    ids = list(user_ids)
    if not ids:
        return {}
    counts: dict[str, int] = {}
    for name, statement in ERASE_ORDER:
        result = await session.execute(text(statement), {"ids": ids})
        counts[name] = rowcount(result)
    return counts


async def erase_account(
    session: AsyncSession,
    *,
    user_id: uuid.UUID,
    tombstone_path: Path,
    avatars_dir: Path | None = None,
    now: datetime | None = None,
) -> dict[str, int]:
    record_tombstone(tombstone_path, user_id=user_id, now=now)
    counts = await erase_owned_rows(session, user_ids=[user_id])
    if avatars_dir is not None:
        (avatars_dir / f"{user_id}.png").unlink(missing_ok=True)
    return counts


def _table_exists(connection: Connection, name: str) -> bool:
    return bool(
        connection.execute(
            text("SELECT to_regclass(:qualified) IS NOT NULL"), {"qualified": f"public.{name}"}
        ).scalar_one()
    )


def _coerce_ids(user_ids: Sequence[uuid.UUID | str]) -> list[uuid.UUID]:
    return [item if isinstance(item, uuid.UUID) else uuid.UUID(str(item)) for item in user_ids]


def reconcile_tombstones(
    connection: Connection, user_ids: Sequence[uuid.UUID | str]
) -> dict[str, int]:
    ids = _coerce_ids(user_ids)
    if not ids:
        return {}
    counts: dict[str, int] = {}
    for name, statement in ERASE_ORDER:
        if not _table_exists(connection, name):
            continue
        result = connection.execute(text(statement), {"ids": ids})
        counts[name] = rowcount(result)
    return counts


def tombstoned_row_counts(
    connection: Connection, user_ids: Sequence[uuid.UUID | str]
) -> dict[str, int]:
    ids = _coerce_ids(user_ids)
    if not ids:
        return {}
    counts: dict[str, int] = {}
    for name, _statement in ERASE_ORDER:
        if not _table_exists(connection, name):
            continue
        identity = column("id" if name == "users" else "user_id")
        query = select(func.count()).select_from(table(name)).where(identity.in_(ids))
        counts[name] = int(connection.execute(query).scalar_one())
    return counts


def erase_disclosure(retention_days: int = 30) -> dict[str, Any]:
    return {
        "deletes_owned_papers_and_editions": True,
        "anonymous_keepsake": False,
        "backup_retention_days": retention_days,
        "erasure_tombstones_outside_backups": True,
        "restore_reapplies_erasures": True,
        "backup_expiry": BACKUP_EXPIRY_DISCLOSURE,
    }
