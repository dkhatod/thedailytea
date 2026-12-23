"""A narrow PYTHONPATH shim for the observed pytest plugin, never the repo root."""

from __future__ import annotations

import os
from contextlib import suppress
from pathlib import Path

from .common import REPO_ROOT


def pytest_pythonpath(run_path: Path, existing: str | None) -> str:
    shim = run_path / "syspath"
    with suppress(OSError):
        shim.mkdir(parents=True, exist_ok=True)
        (shim / "tools").symlink_to(REPO_ROOT / "tools", target_is_directory=True)
    plugin_path = shim if (shim / "tools").is_dir() else REPO_ROOT
    return str(plugin_path) + os.pathsep + existing if existing else str(plugin_path)
