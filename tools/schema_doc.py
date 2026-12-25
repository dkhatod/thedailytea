"""Fail-closed schema-doc gate: check or regenerate `docs/schema.md` section 3 from Postgres.

The generator (`scripts/gen_schema_doc.py`) documents the catalog of a live database. A check over
an unreachable, unmigrated or wrong-branch database is not a measurement: this module refuses
(exit 2 NOT MEASURED) unless the database is reachable and at this tree's Alembic head, and exit 1
when the committed generated block is stale. Integration (wave/land tip) passes `fresh=True`: a
disposable database is created on the configured server, migrated from *this tree's* migrations,
read for the DDL and dropped. No database, create/migrate failure or stale docs never reads green.

Exit: 0 up to date or regenerated · 1 stale/missing markers (check) · 2 NOT MEASURED.
"""

from __future__ import annotations

import os
import re
import sys
import uuid
from collections.abc import Iterator
from contextlib import contextmanager
from pathlib import Path

from sqlalchemy import Engine, create_engine
from sqlalchemy.engine import make_url
from sqlalchemy.exc import OperationalError, SQLAlchemyError

ROOT = Path(__file__).resolve().parents[1]
for _path in (str(ROOT), str(ROOT / "backend"), str(ROOT / "scripts")):
    if _path not in sys.path:
        sys.path.insert(0, _path)

GREEN, STALE, NOT_MEASURED = 0, 1, 2
DATABASE_NAME = re.compile(r"^tdt_schema_doc_[0-9a-f]{12}$")
CREDENTIALS = re.compile(r"://[^/@\s]+@")


class Unavailable(Exception):
    """A prerequisite outside the tree (database, server, migration run) is not measurable."""


def _redact(text: str) -> str:
    return CREDENTIALS.sub("://***@", text)


def _sync_engine(url: str, *, autocommit: bool = False) -> Engine:
    from app.db import to_sync_url

    options = {"isolation_level": "AUTOCOMMIT"} if autocommit else {}
    return create_engine(to_sync_url(url), **options)


def _env_candidates(root: Path) -> list[Path]:
    """`.env` next to this tree, then the common checkout's when this is a linked worktree."""
    found = [root / ".env"]
    git_file = root / ".git"
    if git_file.is_file():
        line = git_file.read_text(encoding="utf-8").strip()
        if line.startswith("gitdir:"):
            gitdir = Path(line.split(":", 1)[1].strip())
            if not gitdir.is_absolute():
                gitdir = (root / gitdir).resolve()
            if len(gitdir.parents) > 2:
                found.append(gitdir.parents[2] / ".env")
    return found


def _settings(root: Path):
    from app.config import Settings, load_settings

    try:
        return load_settings()
    except Exception as primary:
        for candidate in _env_candidates(root):
            if not candidate.is_file():
                continue
            try:
                return Settings(_env_file=str(candidate))
            except Exception as exc:
                raise primary from exc
        raise primary


def _code_heads(root: Path) -> tuple[str, ...]:
    from alembic.config import Config
    from alembic.script import ScriptDirectory

    config = Config()
    config.set_main_option("script_location", str(root / "backend" / "migrations"))
    return tuple(ScriptDirectory.from_config(config).get_heads())


def _migrate_disposable(root: Path, settings, fresh_url: str) -> None:
    from app.migrations import alembic_config, run_migrations

    keys = ("DATABASE_URL", "DATABASE_DIRECT_URL", "SECRETS_KEY")
    saved = {key: os.environ.get(key) for key in keys}
    os.environ.update(
        {
            "DATABASE_URL": fresh_url,
            "DATABASE_DIRECT_URL": fresh_url,
            "SECRETS_KEY": settings.secrets_key.get_secret_value(),
        }
    )
    engine = None
    try:
        engine = _sync_engine(fresh_url)
        run_migrations(engine, alembic_config(root), revision="head")
    except Exception as exc:
        text = str(exc).strip()
        detail = _redact(text.splitlines()[-1]) if text else ""
        raise Unavailable(
            f"migrate failed on the disposable database ({type(exc).__name__}): {detail[:200]}"
        ) from exc
    finally:
        if engine is not None:
            engine.dispose()
        for key, value in saved.items():
            if value is None:
                os.environ.pop(key, None)
            else:
                os.environ[key] = value


@contextmanager
def _fresh_database(root: Path, settings, admin_url: str) -> Iterator[str]:
    name = f"tdt_schema_doc_{uuid.uuid4().hex[:12]}"
    if not DATABASE_NAME.fullmatch(name):
        raise Unavailable("refused: disposable database name outside the fixed pattern")
    admin = _sync_engine(admin_url, autocommit=True)
    created = False
    try:
        try:
            with admin.connect() as conn:
                conn.exec_driver_sql(f'CREATE DATABASE "{name}"')
            created = True
        except (OperationalError, SQLAlchemyError) as exc:
            raise Unavailable(
                f"cannot create a disposable database ({type(exc).__name__})"
            ) from exc
        fresh_url = make_url(admin_url).set(database=name).render_as_string(hide_password=False)
        _migrate_disposable(root, settings, fresh_url)
        yield fresh_url
    finally:
        if created:
            try:
                with admin.connect() as conn:
                    conn.exec_driver_sql(f'DROP DATABASE IF EXISTS "{name}" WITH (FORCE)')
            except SQLAlchemyError:
                pass
        admin.dispose()


def _engine(url: str) -> Engine:
    return _sync_engine(url)


def _split_document(text: str) -> tuple[str, str, str] | None:
    from derive_manifest import SCHEMA_BEGIN, SCHEMA_END  # pyrefly: ignore[missing-import]

    if text.count(SCHEMA_BEGIN) != 1 or text.count(SCHEMA_END) != 1:
        return None
    prefix, rest = text.split(SCHEMA_BEGIN, 1)
    body, suffix = rest.split(SCHEMA_END, 1)
    return prefix, body, suffix


def _status(
    root: Path, url: str, *, doc: Path | None = None, write: bool = False
) -> tuple[int, str]:
    doc_path = doc or (root / "docs" / "schema.md")
    label = "docs/schema.md" if doc is None else str(doc_path)
    try:
        engine = _engine(url)
    except Exception as exc:
        return (
            NOT_MEASURED,
            f"[schema-doc] NOT MEASURED: database URL invalid ({type(exc).__name__})",
        )
    try:
        try:
            heads = _code_heads(root)
        except Exception as exc:
            return (
                NOT_MEASURED,
                f"[schema-doc] NOT MEASURED: cannot read migrations ({type(exc).__name__})",
            )
        if len(heads) != 1:
            return NOT_MEASURED, (
                f"[schema-doc] NOT MEASURED: tree has {len(heads)} Alembic heads "
                f"({', '.join(heads) or 'none'}); merge them before checking docs/schema.md"
            )
        head = heads[0]
        try:
            with engine.connect() as conn:
                try:
                    actual = conn.exec_driver_sql(
                        "SELECT version_num FROM alembic_version"
                    ).scalar_one_or_none()
                except SQLAlchemyError:
                    actual = None
        except OperationalError as exc:
            return NOT_MEASURED, (
                f"[schema-doc] NOT MEASURED: no database reachable ({type(exc).__name__})"
            )
        if actual != head:
            where = (
                "has no Alembic revision (empty or never migrated)"
                if actual is None
                else f"is at Alembic revision {actual}"
            )
            return NOT_MEASURED, (
                f"[schema-doc] NOT MEASURED: database {where}, tree head is {head}; migrate this "
                "database at the tip before checking docs/schema.md"
            )
        try:
            from scripts import gen_schema_doc as generator

            generated = generator.render(generator.fetch(engine))
        except OperationalError as exc:
            return NOT_MEASURED, (
                f"[schema-doc] NOT MEASURED: no database reachable ({type(exc).__name__})"
            )
    finally:
        engine.dispose()
    if not doc_path.is_file():
        return STALE, f"[schema-doc] {label} is missing"
    text = doc_path.read_text(encoding="utf-8")
    split = _split_document(text)
    if split is None:
        return STALE, f"[schema-doc] {label} is missing the generated markers"
    prefix, _body, suffix = split
    updated = prefix + generated + suffix
    if updated == text:
        return GREEN, "[schema-doc] up to date"
    if not write:
        return STALE, f"[schema-doc] {label} is stale. Run: uv run python scripts/gen_schema_doc.py"
    doc_path.write_text(updated, encoding="utf-8")
    return GREEN, f"[schema-doc] regenerated {label}"


def run(
    root: Path = ROOT,
    *,
    check: bool = True,
    fresh: bool = False,
    url: str | None = None,
    doc: Path | None = None,
) -> tuple[int, str]:
    """Check (or write) the generated DDL; fail closed when the database is not measurable."""
    if url is not None and not fresh:
        return _status(root, url, doc=doc, write=not check)
    try:
        settings = _settings(root)
    except Exception as exc:
        return NOT_MEASURED, (
            f"[schema-doc] NOT MEASURED: database settings unavailable ({type(exc).__name__})"
        )
    target = url or str(settings.database_direct_url or settings.database_url)
    if not fresh:
        return _status(root, target, doc=doc, write=not check)
    try:
        with _fresh_database(root, settings, target) as fresh_url:
            return _status(root, fresh_url, doc=doc, write=not check)
    except Unavailable as exc:
        return NOT_MEASURED, f"[schema-doc] NOT MEASURED: {exc}"
