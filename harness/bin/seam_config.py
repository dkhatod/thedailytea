"""Load product seam checks from pyproject.toml for the harness config."""

from __future__ import annotations

import sys
import tomllib
from pathlib import Path
from typing import Any

CONFIG_FILE = "pyproject.toml"


class ConfigError(ValueError):
    """Missing or malformed [tool.tdt.seam_checks] configuration."""


def read_seam_checks(root: Path) -> dict[str, Any]:
    pyproject = root / CONFIG_FILE
    try:
        raw = pyproject.read_bytes()
    except OSError as exc:
        raise ConfigError(f"{pyproject}: cannot read: {exc.strerror or exc}") from exc
    try:
        project = tomllib.loads(raw.decode("utf-8"))
    except Exception as exc:
        raise ConfigError(f"{pyproject}: malformed TOML: {exc}") from exc
    tool = project.get("tool") if isinstance(project, dict) else None
    tdt = tool.get("tdt") if isinstance(tool, dict) else None
    seam = tdt.get("seam_checks") if isinstance(tdt, dict) else None
    if not isinstance(seam, dict):
        raise ConfigError(f"{pyproject}: missing [tool.tdt.seam_checks]")
    return seam


def with_seam_checks(merged: dict[str, Any], root: Path) -> dict[str, Any]:
    merged.pop("seam_checks", None)
    try:
        merged["seam_checks"] = read_seam_checks(root)
    except ConfigError as exc:
        print(f"[error] {exc}", file=sys.stderr)
        sys.exit(2)
    return merged
