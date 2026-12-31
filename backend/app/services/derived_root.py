"""Where the derived picture stores live: one application data root, never the cwd."""

from __future__ import annotations

import os
from pathlib import Path


def app_data_root() -> Path:
    """The explicit application data root: TDT_DATA_DIR or the XDG user data dir."""
    configured = os.environ.get("TDT_DATA_DIR")
    if configured and configured.strip():
        return Path(configured).expanduser()
    xdg = os.environ.get("XDG_DATA_HOME")
    base = Path(xdg).expanduser() if xdg and xdg.strip() else Path.home() / ".local" / "share"
    return base / "dailytea"


def root_from_env() -> Path:
    """The store the process writes and reads: one anchored directory, configurable, disposable."""
    explicit = os.environ.get("DERIVED_PICTURE_DIR")
    if explicit and explicit.strip():
        return Path(explicit).expanduser()
    return app_data_root() / "derived-pictures"


__all__ = ["app_data_root", "root_from_env"]
