"""Load product seam checks from pyproject.toml for the harness config."""

from __future__ import annotations

import sys
import tomllib
from pathlib import Path
from typing import Any


def with_seam_checks(merged: dict[str, Any], root: Path) -> dict[str, Any]:
    merged.pop("seam_checks", None)
    pyproject = root / "pyproject.toml"
    if not pyproject.exists():
        return merged
    try:
        project = tomllib.loads(pyproject.read_bytes().decode("utf-8"))
    except OSError as exc:
        print(f"[error] cannot read {pyproject}: {exc}", file=sys.stderr)
        sys.exit(2)
    except Exception as exc:
        print(f"[error] pyproject.toml is malformed: {exc}", file=sys.stderr)
        sys.exit(2)
    tool = project.get("tool") if isinstance(project, dict) else None
    tdt = tool.get("tdt") if isinstance(tool, dict) else None
    seam = tdt.get("seam_checks") if isinstance(tdt, dict) else None
    if isinstance(seam, dict):
        merged["seam_checks"] = seam
    return merged
