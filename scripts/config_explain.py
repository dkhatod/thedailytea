"""Explain every `Settings` key: default, type, what it changes, and where it is declared.

    make config                 # key · default · type · what it changes · source
    make config KEY=<name>      # one key, plus the environment variables that set it

The table is read from `backend/app/config.py`'s pydantic model (`Settings.model_fields`), never
from a second hand-written list: a field added without a `description` shows up in the `MISSING`
line with no invented sentence, and the count can only change when the model changes. Importing
the class does not construct `Settings` or start the app, so no credentials, database or `.env`
are needed.

Exit codes: 0 the model was read and the table printed (`MISSING` is a report, not a red);
1 `--key` named a key the model does not declare; 2 `NOT MEASURED` the model could not be
imported or read, with the import error on stderr and nothing on stdout.
"""

from __future__ import annotations

import argparse
import inspect
import re
import sys
from collections.abc import Sequence
from dataclasses import dataclass
from pathlib import Path
from typing import Any

from pydantic_core import PydanticUndefined

ROOT = Path(__file__).resolve().parents[1]
BACKEND = ROOT / "backend"
TABLE_HEADING = ("KEY", "DEFAULT", "TYPE", "WHAT IT CHANGES", "SOURCE")
PROFILES = ("development", "test", "production")
ENV_EXAMPLE = ROOT / ".env.example"
ENV_KEY = re.compile(r"^([A-Z][A-Z0-9_]*)=")
EXTERNAL_ENV_KEYS = frozenset(
    {
        "API_PORT",
        "WEB_PORT",
        "WEB_HOST",
        "POSTGRES_USER",
        "POSTGRES_PASSWORD",
        "POSTGRES_DB",
        "POSTGRES_PORT",
        "RUN_WORKER",
        "TDT_VAULT_PATH",
        "TDT_VAULT_HOST_PATH",
        "INSTALL_STEALTH",
    }
)


@dataclass(frozen=True)
class Row:
    """One Settings field as the table shows it."""

    key: str
    default: str
    type: str
    description: str | None
    source: str

    def description_cell(self) -> str:
        if self.description:
            return self.description
        return "MISSING — no description on this field; the owner must add one"


def _rel(path: Path) -> str:
    try:
        return str(path.relative_to(ROOT))
    except ValueError:
        return str(path)


def _type_label(annotation: Any) -> str:
    if isinstance(annotation, type):
        return annotation.__name__
    text = str(annotation)
    for prefix in ("typing.", "pydantic.networks.", "pydantic.types.", "pydantic_core."):
        text = text.replace(prefix, "")
    return text


def _default_label(field: Any) -> str:
    default = field.default
    if default is PydanticUndefined:
        return "(required)"
    if default is None:
        return "None"
    if default == "":
        return '""'
    return str(default)


def _source(model: type, name: str) -> str:
    """`file:field` for the class in the MRO that declares the field."""
    for cls in model.__mro__:
        if name in inspect.get_annotations(cls, eval_str=False):
            module = sys.modules.get(cls.__module__)
            path = getattr(module, "__file__", None)
            if path:
                return f"{_rel(Path(path))}:{name}"
            return f"{cls.__module__}:{name}"
    return name


def _description(field: Any) -> str | None:
    text = getattr(field, "description", None)
    if isinstance(text, str) and text.strip():
        return text.strip()
    return None


def _profile_default(key: str, profile: str | None) -> str | None:
    if profile is None:
        return None
    if str(BACKEND) not in sys.path:
        sys.path.insert(0, str(BACKEND))
    from app.config_profiles import ConfigProfile, profile_default

    value = profile_default(key, ConfigProfile(profile))
    return None if value is None else str(value)


def rows_for(model: type, profile: str | None = None) -> list[Row]:
    """One Row per `model_fields` entry, in declaration order."""
    rows: list[Row] = []
    for name, field in model.model_fields.items():
        effective = _profile_default(name, profile)
        rows.append(
            Row(
                key=name,
                default=effective if effective is not None else _default_label(field),
                type=_type_label(field.annotation),
                description=_description(field),
                source=_source(model, name),
            )
        )
    return rows


def missing(rows: Sequence[Row]) -> list[str]:
    """Keys with no field description; listed, never given an invented sentence."""
    return [row.key for row in rows if row.description is None]


def _widths(rows: Sequence[Row]) -> list[int]:
    cells = [(row.key, row.default, row.type, row.description_cell(), row.source) for row in rows]
    return [
        max(
            len(TABLE_HEADING[i]),
            *(len(cell[i]) for cell in cells),
        )
        if cells
        else len(TABLE_HEADING[i])
        for i in range(len(TABLE_HEADING))
    ]


def render_table(rows: Sequence[Row]) -> str:
    widths = _widths(rows)
    lines: list[str] = [
        "  ".join(TABLE_HEADING[i].ljust(widths[i]) for i in range(len(TABLE_HEADING))),
        "  ".join("-" * width for width in widths),
    ]
    for row in rows:
        cells = (row.key, row.default, row.type, row.description_cell(), row.source)
        lines.append("  ".join(cells[i].ljust(widths[i]) for i in range(len(TABLE_HEADING))))
    names = missing(rows)
    if names:
        listed = ", ".join(f"{row.key} ({row.source})" for row in rows if row.key in names)
        lines.append(f"MISSING: {len(names)} key(s) with no explanation: {listed}")
    else:
        lines.append("MISSING: none — every key has a description on its field")
    return "\n".join(lines)


def _env_names(key: str, field: Any) -> list[str]:
    """Only the env var names pydantic-settings really reads for this field.

    `Settings` sets `validate_by_name=True` and no `env_prefix`, and matching is
    case-insensitive: a field with no alias reads its own name (`EDITION_PAGES_MAX`, never
    `TDT_EDITION_PAGES_MAX`), and an `AliasChoices` field reads its declared names plus its own
    name. Printing a fixed `TDT_` spelling was false for 26 of 30 keys.
    """
    names = {key.upper()}
    alias = getattr(field, "validation_alias", None) or getattr(field, "alias", None)
    choices = getattr(alias, "choices", None)
    if choices:
        names.update(str(choice).upper() for choice in choices)
    elif isinstance(alias, str):
        names.add(alias.upper())
    return sorted(names)


def render_key(row: Row, field: Any, profile: str | None = None) -> str:
    lines = [f"key: {row.key}"]
    if profile is not None:
        lines.append(f"profile: {profile}")
    lines.extend(
        [
            f"env: {', '.join(_env_names(row.key, field))}",
            f"default: {row.default}",
            f"type: {row.type}",
            f"source: {row.source}",
            f"what it changes: {row.description_cell()}",
        ]
    )
    return "\n".join(lines)


def load_model(backend: Path = BACKEND) -> type:
    """Import the Settings class without constructing it or starting the app."""
    if str(backend) not in sys.path:
        sys.path.insert(0, str(backend))
    from app.config import Settings

    return Settings


def _documented_keys(text: str) -> tuple[set[str], set[str]]:
    documented: set[str] = set()
    active: set[str] = set()
    for raw in text.splitlines():
        line = raw.strip()
        commented = line.startswith("#")
        if commented:
            line = line.lstrip("#").strip()
        match = ENV_KEY.match(line)
        if not match:
            continue
        key = match.group(1)
        documented.add(key)
        if not commented:
            active.add(key)
    return documented, active


def check_env_example(model: type, path: Path) -> list[str]:
    text = path.read_text(encoding="utf-8")
    documented, active = _documented_keys(text)
    settings_names = {
        env for key, field in model.model_fields.items() for env in _env_names(key, field)
    }
    problems = [
        f"unknown active key in {_rel(path)}: {key}"
        for key in sorted(active - settings_names - EXTERNAL_ENV_KEYS)
    ]
    problems.extend(
        f"unknown documented key in {_rel(path)}: {key}"
        for key in sorted(documented - settings_names - EXTERNAL_ENV_KEYS)
    )
    for key, field in model.model_fields.items():
        names = _env_names(key, field)
        if not documented.intersection(names):
            problems.append(
                f"Settings field {key} ({', '.join(names)}) is not documented in {_rel(path)}"
            )
    return problems


def _parse(argv: Sequence[str] | None) -> argparse.Namespace:
    parser = argparse.ArgumentParser(
        prog="config_explain.py",
        description="Explain every Settings key from the pydantic model.",
    )
    parser.add_argument("--key", help="explain one key instead of the whole table")
    parser.add_argument("--profile", help="show profile-resolved effective defaults")
    parser.add_argument(
        "--check-env-example",
        nargs="?",
        const=ENV_EXAMPLE,
        default=None,
        metavar="PATH",
        help="check .env.example against the Settings env surface",
    )
    return parser.parse_args(argv)


def main(argv: Sequence[str] | None = None) -> int:
    args = _parse(argv)
    if args.profile is not None and args.profile not in PROFILES:
        print(f"NOT MEASURED: unknown profile: {args.profile}", file=sys.stderr)
        return 2
    try:
        model = load_model()
        rows = rows_for(model, args.profile)
    except Exception as exc:
        print(f"NOT MEASURED: cannot read Settings from {_rel(BACKEND)}: {exc!r}", file=sys.stderr)
        return 2
    if args.check_env_example is not None:
        path = Path(args.check_env_example)
        try:
            problems = check_env_example(model, path)
        except OSError as exc:
            print(f"NOT MEASURED: cannot read {_rel(path)}: {exc!r}", file=sys.stderr)
            return 2
        if problems:
            for problem in problems:
                print(problem)
            return 1
        print(f"env example: {len(model.model_fields)} Settings fields documented in {_rel(path)}")
        return 0
    if args.key:
        row = next((candidate for candidate in rows if candidate.key == args.key), None)
        if row is None:
            print(f"no such key: {args.key}", file=sys.stderr)
            return 1
        print(render_key(row, model.model_fields[args.key], args.profile))
        return 0
    print(render_table(rows))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
