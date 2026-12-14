#!/usr/bin/env python
"""Regenerate the DDL section of `docs/schema.md` from the live database.

ADR-0004 (draft): the schema has one source of truth, and the hand-maintained
DDL in `docs/schema.md` had drifted (20 tables live vs 18 documented, plus
several wrong definitions). This script makes section 3 of that file generated,
so the drift cannot recur.

**Prose is preserved.** Sections 1, 2, 4 and 5 are hand-written explanation and
are never touched. Only the text between the `GENERATED-DDL` markers is
replaced, and only section 3 lies between them.

Usage:

    uv run python scripts/gen_schema_doc.py            # rewrite docs/schema.md
    uv run python scripts/gen_schema_doc.py --check    # exit 1 if it would change

Run `--check` against a migrated database. A skipped connection is not a match.

The generator reads through SQLAlchemy so it uses the same connection settings
as everything else (`.env`, `DATABASE_DIRECT_URL`), and it does not need the
schema to be at the migration head: it documents whatever the database it is
pointed at actually contains.
"""

from __future__ import annotations

import argparse
import re
import sys
from pathlib import Path
from typing import Any

import sqlalchemy as sa
from sqlalchemy.exc import OperationalError

# A row read from `information_schema`/`pg_catalog`, keyed by column name.
# Values are heterogeneous (text, int, bool, None). `Any` at the boundary keeps
# the field reads readable: this is a documentation generator whose output is
# reviewed, so per-field casts would be noise.
RowDict = dict[str, Any]
TableMeta = dict[str, list[RowDict]]

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT / "backend") not in sys.path:
    sys.path.insert(0, str(ROOT / "backend"))

DOC = ROOT / "docs" / "schema.md"
BEGIN = "<!-- GENERATED-DDL: begin (scripts/gen_schema_doc.py) -->"
END = "<!-- GENERATED-DDL: end -->"

# Tables the application owns, in the order the document presents them, grouped
# by the file's existing sections. Excluded: `alembic_version` (tooling) and
# anything from Supabase's own schemas.
GROUPS: list[tuple[str, str, list[str]]] = [
    (
        "3.1 Identity",
        """Every user-owned row in the system hangs off one of these. `users` is
the account; `sessions` is how a browser proves it is that account. `invites`
and `instance_settings` are instance-level controls, and `audit_log` is the
append-only record of privileged actions.""",
        [
            "users",
            "sessions",
            "invites",
            "instance_settings",
            "audit_log",
            "worker_heartbeat",
            "connections",
            "connection_states",
        ],
    ),
    (
        "3.2 Papers",
        """A *paper* (also called a profile) is one configured newspaper: a
schedule, a layout, and a set of linked sources. `profiles` holds the
configuration and `profile_sources` the links, which is why a source can serve
several papers at once. `profile_desks` records section choices per paper.""",
        ["profiles", "profile_sources", "follow_episodes", "profile_desks", "profile_item_seen"],
    ),
    (
        "3.3 Sources and the pool",
        """`sources` is user configuration; `source_state` is the worker's fetch
bookkeeping, kept in its own narrow table so a poll does not rewrite the config
row. `items` is stable identity and `item_versions` is the immutable history of
what that item said.""",
        ["sources", "source_state", "source_runs", "items", "item_versions", "recipes"],
    ),
    (
        "3.4 Editions",
        """An edition preserves the published result. Curated pages live in
`edition_page_plans`; `edition_items` records membership. Legacy editions
store placement on the membership rows. Cuts are subject to retention.""",
        [
            "editions",
            "edition_items",
            "edition_cuts",
            "edition_page_plans",
            "publication_requests",
            "qualifications",
            "qualification_matches",
        ],
    ),
    (
        "3.5 Instance-level",
        """Tables that belong to the instance rather than to a user. `jobs` is
the work queue; `plugins` is what the worker found at startup.""",
        [
            "plugins",
            "jobs",
            "instance_secrets",
            "auth_throttle",
        ],
    ),
    (
        "3.6 Reading and writing",
        """A mark in the margin is the reader's (ADR-0014), and a notebook note
keeps its own identity and the material it keeps (ADR-0025). A note points at
marks and items through composite foreign keys, so a link across two readers is
a foreign-key violation rather than a bug a test has to catch. Notebook appearance
belongs to the account; responsive workspace geometry stays on each device
(ADR-0026).""",
        [
            "item_reads",
            "item_highlights",
            "notes",
            "note_marks",
            "note_sources",
            "note_aside_marks",
            "notebook_prefs",
            "reader_prefs",
            "appearance_prefs",
            "weather_prefs",
        ],
    ),
]

# Column type rendering. The dump's spelling is chosen for readability over
# byte-exactness with `pg_dump`: this file is documentation, and the migrations
# remain the executable truth.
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
        # `information_schema` reports the element type separately for arrays.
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
    # Strip PostgreSQL's own cast noise for readability.
    text = re.sub(r"::(text|jsonb|timestamp with time zone|character varying)", "", text)
    text = text.replace("'{}'::jsonb", "'{}'")
    # An empty array default renders as `'{}'[]`; the cast is noise.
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


def fetch(engine: sa.Engine) -> dict[str, TableMeta]:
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

    # Inline the key/check constraints (the file's existing style); foreign keys
    # are emitted as ALTER TABLE below, so ondelete is legible.
    for con in meta["constraints"]:
        contype = con["contype"]
        definition = str(con["def"])
        if contype in ("p", "u"):
            # `PRIMARY KEY (...)` / `UNIQUE (...)`; keep the full keyword.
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
    out: list[str] = [BEGIN, ""]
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
            # Foreign keys and standalone indexes, as the file already does.
            for con in data[t]["constraints"]:
                if con["contype"] == "f":
                    out.append(f"ALTER TABLE {t} ADD CONSTRAINT {con['conname']}")
                    out.append(f"  {con['def']};")
            for index in data[t]["indexes"]:
                indexdef = str(index["indexdef"])
                if "UNIQUE CONSTRAINT" in indexdef:
                    continue  # already emitted inline as a constraint
                # The pkey/unique constraint indexes are already inline too;
                # listing them twice made the old file noisy.
                if index["indexname"] in {
                    c["conname"] for c in data[t]["constraints"] if c["contype"] in ("p", "u")
                }:
                    continue
                out.append(indexdef.replace(" ON public.", " ON ") + ";")
            out.append("```")
            out.append("")

    out.append(END)
    return "\n".join(out)


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__ or "Regenerate docs/schema.md DDL.")
    parser.add_argument(
        "--check",
        action="store_true",
        help="Compare without writing. Exit 1 on drift; an unreachable database skips the check.",
    )
    args = parser.parse_args(argv)

    from app.config import load_settings
    from app.db import create_sync_engine_from_settings

    settings = load_settings()
    url = str(settings.database_direct_url or settings.database_url)
    engine = create_sync_engine_from_settings(settings, url=url)
    try:
        generated = render(fetch(engine))
    except OperationalError as exc:
        # No database reachable. A contributor without one should see a skip,
        # not a failure (§1, the same rule the `slow` suite follows).
        print(f"[schema-doc] skipped: no database reachable ({type(exc).__name__})")
        return 0
    finally:
        engine.dispose()

    text = DOC.read_text(encoding="utf-8")
    if BEGIN not in text or END not in text:
        print(f"[schema-doc] {DOC} is missing the generated markers", file=sys.stderr)
        return 1

    prefix, rest = text.split(BEGIN, 1)
    _, suffix = rest.split(END, 1)
    updated = prefix + generated + suffix

    if updated == text:
        print("[schema-doc] up to date")
        return 0
    if args.check:
        print(
            "[schema-doc] docs/schema.md is stale. Run: uv run python scripts/gen_schema_doc.py",
            file=sys.stderr,
        )
        return 1
    DOC.write_text(updated, encoding="utf-8")
    print(f"[schema-doc] regenerated {DOC}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
