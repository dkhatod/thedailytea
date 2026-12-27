"""`docs/schema.md` section 3 is generated: every table must belong to a group.

`tools/schema_doc.py` owns the fetch/render/gate and its `GROUPS`; `scripts/gen_schema_doc.py`
is a thin CLI delegate over it. The owner prints a “Review these tables” placeholder for any table
not named in `GROUPS`; a new migration adds a table and the catalog silently grows an ungrouped
row. This test reads the committed `docs/schema.md` DDL against the owner's groups, requires the
`edition_plan_wire` row to stay in the Editions group (ADR-0197), and proves the CLI is fail-closed.
"""

from __future__ import annotations

import importlib.util
import os
import re
import sys
from pathlib import Path
from types import ModuleType
from typing import Any

ROOT = Path(__file__).resolve().parents[2]
SCHEMA = ROOT / "docs" / "schema.md"
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from harness.core import proc  # noqa: E402  # pyrefly: ignore[missing-import]
from tools import schema_doc  # noqa: E402


def load_delegate() -> ModuleType:
    """`scripts/gen_schema_doc.py` is a thin CLI delegate: load it by path, never as a gate."""
    spec = importlib.util.spec_from_file_location(
        "gen_schema_doc_under_test", ROOT / "scripts" / "gen_schema_doc.py"
    )
    assert spec and spec.loader, "scripts/gen_schema_doc.py is missing"
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def test_every_generated_table_is_in_a_documented_group() -> None:
    grouped = {name for _title, _blurb, tables in schema_doc.GROUPS for name in tables}
    created = set(re.findall(r"^CREATE TABLE ([a-z_][a-z0-9_]*)", SCHEMA.read_text(), re.M))
    assert created, "docs/schema.md has no generated DDL"
    # `read_clearings` predates this pin: it sits in the generator's review placeholder at
    # the base. Naming it here keeps a *new* ungrouped table a red without hiding the debt.
    ungrouped = created - grouped - {"alembic_version"}
    assert ungrouped <= {"read_clearings"}, (
        f"tables in docs/schema.md but not in schema_doc.GROUPS: {sorted(ungrouped)}"
    )


def test_the_editions_group_names_the_reader_wire_table() -> None:
    editions = next(
        tables for title, _blurb, tables in schema_doc.GROUPS if title == "3.4 Editions"
    )
    assert "edition_plan_wire" in editions
    assert "edition_page_plans" in editions


#: A small captured `fetch()` answer: every type spelling, default, constraint and index
#: `render()` prints. The golden below pins the generator's *output*; a change to
#: `_fmt_type`/`_fmt_default`/`_render_table` that the document does not want reds here.
FIXTURE: dict[str, Any] = {
    "widgets": {
        "columns": [
            {
                "column_name": name,
                "data_type": data_type,
                "character_maximum_length": length,
                "is_nullable": nullable,
                "column_default": default,
                "is_identity": identity,
                "is_generated": "NEVER",
                "udt_name": udt,
            }
            for name, data_type, length, nullable, default, identity, udt in (
                ("id", "uuid", None, "NO", "gen_random_uuid()", "NO", "uuid"),
                ("name", "character varying", 40, "NO", None, "NO", "varchar"),
                ("count", "integer", None, "NO", "0", "NO", "int4"),
                ("ratio", "double precision", None, "YES", "0.5", "NO", "float8"),
                ("flags", "ARRAY", None, "NO", "'{}'::text[]", "NO", "_text"),
                ("meta", "jsonb", None, "YES", "'{}'::jsonb", "NO", "jsonb"),
                ("at", "timestamp with time zone", None, "NO", "now()", "NO", "timestamptz"),
                ("day", "date", None, "YES", None, "NO", "date"),
                ("blob", "bytea", None, "YES", None, "NO", "bytea"),
                ("seq", "bigint", None, "NO", None, "YES", "int8"),
                ("ok", "boolean", None, "NO", "true", "NO", "bool"),
            )
        ],
        "constraints": [
            {"conname": "widgets_pkey", "contype": "p", "def": "PRIMARY KEY (id)"},
            {"conname": "widgets_name_key", "contype": "u", "def": "UNIQUE (name)"},
            {"conname": "widgets_count_check", "contype": "c", "def": "CHECK ((count >= 0))"},
            {
                "conname": "widgets_owner_fkey",
                "contype": "f",
                "def": "FOREIGN KEY (owner_id) REFERENCES users(id)",
            },
        ],
        "indexes": [
            {
                "indexname": "widgets_pkey",
                "indexdef": "CREATE UNIQUE INDEX widgets_pkey ON public.widgets USING btree (id)",
            },
            {
                "indexname": "widgets_name_idx",
                "indexdef": "CREATE INDEX widgets_name_idx ON public.widgets USING btree (name)",
            },
        ],
    }
}

GOLDEN_WIDGETS = """``` sql
CREATE TABLE widgets (
    id UUID DEFAULT gen_random_uuid() NOT NULL,
    name CHARACTER VARYING(40) NOT NULL,
    count INT DEFAULT 0 NOT NULL,
    ratio DOUBLE PRECISION DEFAULT 0.5,
    flags TEXT[] DEFAULT '{}' NOT NULL,
    meta JSONB DEFAULT '{}',
    at TIMESTAMPTZ DEFAULT now() NOT NULL,
    day DATE,
    blob BYTEA,
    seq BIGINT GENERATED BY DEFAULT AS IDENTITY NOT NULL,
    ok BOOLEAN DEFAULT true NOT NULL,
    PRIMARY KEY (id),
    UNIQUE (name),
    CHECK ((count >= 0))
);
ALTER TABLE widgets ADD CONSTRAINT widgets_owner_fkey
  FOREIGN KEY (owner_id) REFERENCES users(id);
CREATE INDEX widgets_name_idx ON widgets USING btree (name);
```"""


def test_the_rendered_output_of_a_table_is_the_committed_golden() -> None:
    """`render()` prints the golden DDL: a wrong column type or default is a red."""
    rendered = schema_doc.render(FIXTURE)
    block = rendered.split("### 3.7 Ungrouped tables", 1)
    assert len(block) == 2, "the ungrouped fixture table must render under the review heading"
    start = block[1].index("``` sql")
    end = block[1].index("```", start + 5) + 3
    assert block[1][start:end] == GOLDEN_WIDGETS


def test_the_script_delegate_maps_cli_flags_and_exit_code(monkeypatch) -> None:
    """`scripts/gen_schema_doc.py` is a thin delegate: flags map to the gate, its code exits."""
    delegate = load_delegate()
    calls: list[tuple[Path, dict[str, Any]]] = []

    def fake_run(root: Path, **kwargs: Any) -> tuple[int, str]:
        calls.append((root, kwargs))
        return 2, "[schema-doc] NOT MEASURED: planted"

    monkeypatch.setattr(delegate.schema_doc, "run", fake_run)
    assert delegate.main(["--check", "--fresh-db"]) == 2
    assert calls == [(ROOT, {"check": True, "fresh": True})]
    assert delegate.schema_doc is schema_doc


def test_schema_doc_source_mode_defers_exact_freshness_with_unknown_not_fresh() -> None:
    stale = "[schema-doc] docs/schema.md is stale. Run: uv run python scripts/gen_schema_doc.py"
    state, detail = schema_doc.freshness_disposition(1, stale, integration=False)
    assert state == "deferred"
    assert "DEFERRED/UNKNOWN" in detail and "integration/wave" in detail
    assert "is stale" in detail and "up to date" not in detail
    fresh = schema_doc.freshness_disposition(0, "[schema-doc] up to date", integration=False)
    assert fresh == ("fresh", "[schema-doc] up to date")


def test_schema_doc_integration_mode_still_fails_stale_docs_exactly() -> None:
    stale = "[schema-doc] docs/schema.md is stale. Run: uv run python scripts/gen_schema_doc.py"
    assert schema_doc.freshness_disposition(1, stale, integration=True) == ("stale", stale)
    blocked = schema_doc.freshness_disposition(
        2, "[schema-doc] NOT MEASURED: planted", integration=True
    )
    assert blocked == ("blocked", "[schema-doc] NOT MEASURED: planted")
    deferred = schema_doc.freshness_disposition(
        2, "[schema-doc] NOT MEASURED: planted", integration=False
    )
    assert deferred[0] == "blocked"


def test_cli_check_fails_closed_when_database_is_unreachable() -> None:
    bad = "postgresql+psycopg://u:p@127.0.0.1:1/none"
    env = {
        **os.environ,
        "DATABASE_URL": bad,
        "DATABASE_DIRECT_URL": bad,
        "SECRETS_KEY": "schema-doc-test-only-key-32-bytes",
    }
    ran = proc.run(
        (sys.executable, "tools/schema_doc.py", "--check"),
        cwd=ROOT,
        env=env,
        timeout=60,
    )
    text = str(ran.stdout) + str(ran.stderr)
    assert ran.code == 2
    assert "NOT MEASURED" in text and "skipped" not in text
