"""Product configuration for visibility layout, data edges and seam checks."""

from __future__ import annotations

import tomllib
from pathlib import Path
from typing import Any

CONFIG_FILE = "pyproject.toml"


class ConfigError(ValueError):
    """A missing or malformed product configuration section."""


def config_path(root: str | Path) -> Path:
    return Path(root) / CONFIG_FILE


def _document(root: str | Path) -> tuple[Path, dict[str, Any]]:
    path = config_path(root)
    try:
        raw = path.read_bytes()
    except OSError as exc:
        raise ConfigError(f"{path}: cannot read: {exc.strerror or exc}") from exc
    try:
        data = tomllib.loads(raw.decode("utf-8"))
    except Exception as exc:
        raise ConfigError(f"{path}: malformed TOML: {exc}") from exc
    if not isinstance(data, dict):
        raise ConfigError(f"{path}: top-level document is not a table")
    return path, data


def _table(root: str | Path, name: str) -> tuple[Path, dict[str, Any]]:
    path, data = _document(root)
    tool = data.get("tool")
    tdt = tool.get("tdt") if isinstance(tool, dict) else None
    table = tdt.get(name) if isinstance(tdt, dict) else None
    if not isinstance(table, dict):
        raise ConfigError(f"{path}: missing [tool.tdt.{name}]")
    return path, table


def _roots(root: str | Path, key: str) -> tuple[str, ...]:
    path, table = _table(root, "visibility")
    value = table.get(key)
    if not isinstance(value, list) or any(not isinstance(item, str) for item in value):
        raise ConfigError(f"{path}: [tool.tdt.visibility].{key} must be a list of strings")
    return tuple(value)


def path_roots(root: str | Path) -> tuple[str, ...]:
    return _roots(root, "path_roots")


def scan_roots(root: str | Path) -> tuple[str, ...]:
    return _roots(root, "scan_roots")


def data_edge_rows(root: str | Path) -> tuple[Path, list[Any]]:
    path, table = _table(root, "visibility")
    rows = table.get("data_edges", [])
    if not isinstance(rows, list):
        raise ConfigError(f"{path}: [tool.tdt.visibility].data_edges must be a list of rows")
    return path, rows


def edge_row_problems(root: str | Path) -> list[str]:
    path, rows = data_edge_rows(root)
    problems: list[str] = []
    for index, row in enumerate(rows, 1):
        label = f"{path}: data edge row {index}"
        if not isinstance(row, dict):
            problems.append(f"{label} is not a table")
            continue
        if not isinstance(row.get("glob"), str):
            problems.append(f"{label} has no string glob")
        tests = row.get("tests")
        if not isinstance(tests, list):
            problems.append(f"{label} has no list of tests")
        elif any(not isinstance(item, str) for item in tests):
            problems.append(f"{label} names a test that is not a string")
        if not isinstance(row.get("why"), str):
            problems.append(f"{label} has no string why")
        if "places" in row and not isinstance(row["places"], bool):
            problems.append(f"{label} has a non-boolean places")
    return problems


def seam_checks(root: str | Path) -> tuple[Path, dict[str, Any]]:
    return _table(root, "seam_checks")


def obligation_table(root: str | Path) -> tuple[Path, dict[str, Any] | None]:
    """The optional `[tool.tdt.obligations]` table, or None when the manifest is absent."""
    path = config_path(root)
    if not path.is_file():
        return path, None
    path, data = _document(root)
    tool = data.get("tool")
    tdt = tool.get("tdt") if isinstance(tool, dict) else None
    table = tdt.get("obligations") if isinstance(tdt, dict) else None
    if table is None:
        return path, None
    if not isinstance(table, dict):
        raise ConfigError(f"{path}: [tool.tdt.obligations] must be a table")
    return path, table
