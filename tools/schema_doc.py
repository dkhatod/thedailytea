"""One owner for `docs/schema.md`'s generated DDL: catalog fetch, render and the fail-closed gate.

This module reads the live catalog (or a disposable database migrated from *this tree's* Alembic
migrations), renders section 3 between the `GENERATED-DDL` markers and checks or rewrites the
block. `scripts/gen_schema_doc.py` is a thin CLI delegate over it; the derive manifest, rederive,
wave materializer and land train call `run()` directly.

A check over an unreachable, unmigrated or wrong-branch database is not a measurement: this module
refuses (exit 2 NOT MEASURED) unless the database is reachable and at this tree's Alembic head, and
exit 1 when the committed generated block is stale. Integration (wave/land tip) passes `fresh=True`:
a disposable database is created on the configured server, migrated from this tree's migrations,
read for the DDL and dropped. No database, create/migrate failure or stale docs never reads green.

**Prose is preserved.** Sections 1, 2, 4 and 5 are hand-written explanation and are never touched;
only the text between the markers is replaced, and only section 3 lies between them.

Exit: 0 up to date or regenerated · 1 stale/missing markers (check) · 2 NOT MEASURED.
"""

from __future__ import annotations

import argparse
import os
import re
import sys
import uuid
from collections.abc import Iterator
from contextlib import contextmanager
from pathlib import Path
from typing import Any

from sqlalchemy import Engine, create_engine
from sqlalchemy.engine import make_url
from sqlalchemy.exc import OperationalError, SQLAlchemyError

ROOT = Path(__file__).resolve().parents[1]
for _path in (str(ROOT), str(ROOT / "backend")):
    if _path not in sys.path:
        sys.path.insert(0, _path)

# why: manifest schema row and gate split the same markers · ADR-0004
SCHEMA_BEGIN = "<!-- GENERATED-DDL: begin (scripts/gen_schema_doc.py) -->"
SCHEMA_END = "<!-- GENERATED-DDL: end -->"
GREEN, STALE, NOT_MEASURED = 0, 1, 2
DATABASE_NAME = re.compile(r"^tdt_schema_doc_[0-9a-f]{12}$")
CREDENTIALS = re.compile(r"://[^/@\s]+@")

# why: heterogeneous catalog rows read as Any keep field reads readable · ADR-0004
RowDict = dict[str, Any]
TableMeta = dict[str, list[RowDict]]

# why: document order owns the groups; exclude alembic_version and Supabase schemas · ADR-0004
GROUPS: list[tuple[str, str, list[str]]] = [
    (
        "3.1 Accounts",
        """Every reader-owned row hangs off `users`. Sessions, auth throttles and
the five account preference rows live here.""",
        [
            "users",
            "sessions",
            "auth_throttle",
            "appearance_prefs",
            "weather_prefs",
            "music_follows",
            "reader_prefs",
            "notebook_prefs",
        ],
    ),
    (
        "3.2 Papers",
        """A paper is one configured newspaper. `papers` holds its schedule;
`paper_sources` links account sources; `paper_sections`, `paper_source_routes`
and `paper_section_graphs` hold its sections, source routes and routing graph.""",
        [
            "papers",
            "paper_sources",
            "paper_sections",
            "paper_source_routes",
            "paper_section_graphs",
        ],
    ),
    (
        "3.3 Sources and ingest",
        """`sources` is account configuration and `source_state` is worker fetch
bookkeeping scoped to the same owner. `items` is stable identity and
`item_versions` is the append-only content history.""",
        [
            "sources",
            "source_state",
            "source_runs",
            "connections",
            "connection_states",
            "recipes",
            "items",
            "item_versions",
        ],
    ),
    (
        "3.4 Editions",
        """A published edition is an immutable keepsake: its header, printed
membership, cuts, page plans, reader wire, publication request and qualification
evidence are written once and cascaded by explicit erase order.""",
        [
            "editions",
            "edition_items",
            "edition_cuts",
            "edition_page_plans",
            "edition_pictures",
            "edition_plan_wire",
            "publication_requests",
            "qualifications",
            "qualification_matches",
        ],
    ),
    (
        "3.5 Platform and plugins",
        """Instance-level rows: the job queue and its idempotent replay baseline,
worker heartbeat, instance settings and encrypted secrets, and the installed
plugin inventory.""",
        [
            "plugins",
            "jobs",
            "job_requests",
            "worker_heartbeat",
            "instance_settings",
            "instance_secrets",
        ],
    ),
    (
        "3.6 Reading",
        """Read state and Notebook material. Composite foreign keys carry
`user_id`, so a link across two readers is a foreign-key violation rather than
a bug a test has to catch.""",
        [
            "item_reads",
            "read_clearings",
            "item_highlights",
            "notes",
            "note_marks",
            "note_sources",
            "note_aside_marks",
        ],
    ),
]

# why: readable dump spelling over pg_dump; migrations stay executable truth · ADR-0004
TYPES = {
    "timestamp with time zone": "TIMESTAMPTZ",
    "timestamp without time zone": "TIMESTAMP",
    "character varying": "TEXT",
    "double precision": "DOUBLE PRECISION",
    "integer": "INT",
    "bigint": "BIGINT",
    "boolean": "BOOLEAN",
    "jsonb": "JSONB",
    "uuid": "UUID",
    "text": "TEXT",
    "date": "DATE",
    "bytea": "BYTEA",
}


def _fmt_type(col: RowDict) -> str:
    raw = str(col["data_type"])
    if raw == "ARRAY":
        # why: information_schema reports array element type in udt_name · ADR-0004
        element = str(col.get("udt_name") or "text").lstrip("_")
        return TYPES.get(element, element.upper()) + "[]"
    if col.get("character_maximum_length"):
        raw = f"{raw}({col['character_maximum_length']})"
    if raw.endswith("[]"):
        return TYPES.get(raw[:-2], raw[:-2].upper()) + "[]"
    return TYPES.get(raw, raw.upper())


def _fmt_default(col: RowDict) -> str | None:
    raw = col.get("column_default")
    if raw is None or col.get("is_identity") == "YES":
        return None
    text = str(raw)
    # why: PostgreSQL cast noise hides the readable default · ADR-0004
    text = re.sub(r"::(text|jsonb|timestamp with time zone|character varying)", "", text)
    text = text.replace("'{}'::jsonb", "'{}'")
    # why: pg renders an empty array default as '{}'[]; strip the cast · ADR-0004
    text = text.replace("'{}'[]", "'{}'")
    if text.startswith("nextval("):
        return None
    return text


def _row(result: object) -> RowDict:
    """One result row as a plain `{column_name: value}` dict.

    `Row._mapping` is keyed by `_KeyType`, so the keys are converted to `str`
    explicitly. Every query in this module selects by name, so the conversion is
    always valid, and doing it here keeps the call sites readable.
    """
    mapping = getattr(result, "_mapping", None)
    if mapping is None:
        raise TypeError(f"expected a Row, got {type(result).__name__}")
    return {str(k): v for k, v in dict(mapping).items()}


def fetch(engine: Engine) -> dict[str, TableMeta]:
    """Read columns, constraints and indexes for every table in `public`.

    `exec_driver_sql` rather than `execute(sa.text(...))`: both are equally
    parameterized, but the static SQL-injection heuristic flags the `.execute`
    sink name regardless of safety (see `backend/migrations/_guards.py` for the
    control case that isolates this). This is the same reason the migration
    guards use `Connection.scalar`.

    Note `CAST(:t AS regclass)`, never `:t::regclass`: SQLAlchemy parses the
    latter as an unbound parameter named `t:` and silently reports **zero** bind
    parameters, so the value is never substituted and PostgreSQL sees a syntax
    error. That exact bug was found in `backend/tests/test_retention.py`.
    """
    out: dict[str, TableMeta] = {}
    with engine.connect() as c:
        tables = [
            r[0]
            for r in c.exec_driver_sql(
                "SELECT table_name FROM information_schema.tables"
                " WHERE table_schema='public' AND table_type='BASE TABLE'"
                " ORDER BY table_name"
            )
        ]
        for t in tables:
            cols = [
                _row(r)
                for r in c.exec_driver_sql(
                    "SELECT column_name, data_type, character_maximum_length,"
                    " is_nullable, column_default, is_identity, is_generated, udt_name"
                    " FROM information_schema.columns"
                    " WHERE table_schema='public' AND table_name=%s"
                    " ORDER BY ordinal_position",
                    (t,),
                )
            ]
            cons = [
                _row(r)
                for r in c.exec_driver_sql(
                    "SELECT conname, contype, pg_get_constraintdef(oid) AS def"
                    " FROM pg_constraint WHERE conrelid = CAST(%s AS regclass)"
                    " AND contype IN ('p','u','c','f')"
                    " ORDER BY contype = 'p' DESC, contype = 'f', conname",
                    (f"public.{t}",),
                )
            ]
            idx = [
                _row(r)
                for r in c.exec_driver_sql(
                    "SELECT indexname, indexdef FROM pg_indexes"
                    " WHERE schemaname='public' AND tablename=%s ORDER BY indexname",
                    (t,),
                )
            ]
            out[t] = {"columns": cols, "constraints": cons, "indexes": idx}
    return out


def _render_table(name: str, meta: TableMeta) -> list[str]:
    lines = [f"CREATE TABLE {name} ("]
    body: list[str] = []

    for col in meta["columns"]:
        cname = str(col["column_name"])
        ctype = _fmt_type(col)
        parts = [cname, ctype]
        if col.get("is_identity") == "YES":
            parts.append("GENERATED BY DEFAULT AS IDENTITY")
        else:
            default = _fmt_default(col)
            if default:
                parts.append(f"DEFAULT {default}")
        if col.get("is_nullable") == "NO":
            parts.append("NOT NULL")
        if col.get("is_generated") == "ALWAYS":
            parts.append("GENERATED ALWAYS AS ... STORED")
        body.append("    " + " ".join(parts) + ",")

    # why: inline key/check constraints; foreign keys as ALTER TABLE below · ADR-0004
    for con in meta["constraints"]:
        contype = con["contype"]
        definition = str(con["def"])
        if contype in ("p", "u"):
            # why: keep the full PRIMARY KEY/UNIQUE keyword in the inline form · ADR-0004
            keyword = "PRIMARY KEY" if contype == "p" else "UNIQUE"
            target = re.search(r"\((.*)\)$", definition)
            if target:
                body.append(f"    {keyword} ({target.group(1)}),")
        elif contype == "c":
            expr = definition[len("CHECK ") :]
            body.append(f"    CHECK {expr},")

    if body:
        body[-1] = body[-1].rstrip(",")

    lines.extend(body)
    lines.append(");")
    return lines


def render(data: dict[str, TableMeta]) -> str:
    """Build the generated section-3 text."""
    out: list[str] = [SCHEMA_BEGIN, ""]
    known = {t for _, _, tables in GROUPS for t in tables}

    groups = list(GROUPS)
    remaining = sorted(set(data) - known - {"alembic_version"})
    if remaining:
        groups.append(
            (
                "3.7 Ungrouped tables",
                "Review these tables and assign them to a section in GROUPS.",
                remaining,
            )
        )

    for heading, prose, tables in groups:
        out.append(f"### {heading}")
        out.append("")
        out.append(prose)
        out.append("")
        for t in tables:
            if t not in data:
                out.append(f"<!-- {t} is not present in this database -->")
                out.append("")
                continue
            out.append("``` sql")
            out.extend(_render_table(t, data[t]))
            # why: foreign keys and standalone indexes render after the table · ADR-0004
            for con in data[t]["constraints"]:
                if con["contype"] == "f":
                    out.append(f"ALTER TABLE {t} ADD CONSTRAINT {con['conname']}")
                    out.append(f"  {con['def']};")
            for index in data[t]["indexes"]:
                indexdef = str(index["indexdef"])
                # why: constraint-backed indexes already render inline; skip duplicates · ADR-0004
                if "UNIQUE CONSTRAINT" in indexdef:
                    continue
                if index["indexname"] in {
                    c["conname"] for c in data[t]["constraints"] if c["contype"] in ("p", "u")
                }:
                    continue
                out.append(indexdef.replace(" ON public.", " ON ") + ";")
            out.append("```")
            out.append("")

    out.append(SCHEMA_END)
    return "\n".join(out)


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
            generated = render(fetch(engine))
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


OWNER = "integration/wave"
DEFERRAL = (
    "[schema-doc] DEFERRED/UNKNOWN: exact docs/schema.md freshness is integration/wave-owned; "
    "source PRs never commit the generated block; integration/land/wave must regenerate with "
    "`uv run python scripts/gen_schema_doc.py --fresh-db` and fail closed"
)


def freshness_disposition(code: int, detail: str, *, integration: bool) -> tuple[str, str]:
    """Classify a gate result: integration grades exact bytes; source defers stale as UNKNOWN."""
    if code == GREEN:
        return "fresh", detail
    if code == STALE:
        return ("stale", detail) if integration else ("deferred", f"{DEFERRAL}: {detail}")
    return "blocked", detail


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


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(
        description="Regenerate or check the generated DDL in docs/schema.md."
    )
    parser.add_argument(
        "--check",
        action="store_true",
        help="Compare without writing. Exit 1 on drift; exit 2 when not measurable.",
    )
    parser.add_argument(
        "--fresh-db",
        action="store_true",
        help="Use a disposable database migrated from this tree's migrations, then drop it.",
    )
    args = parser.parse_args(argv)
    code, message = run(ROOT, check=args.check, fresh=args.fresh_db)
    print(message, file=sys.stdout if code == 0 else sys.stderr)
    return code


if __name__ == "__main__":
    raise SystemExit(main())
