"""Where the built-in plugins live beside the backend package."""

from __future__ import annotations

from pathlib import Path

BUILTIN_PLUGINS_DIR = Path(__file__).resolve().parents[3] / "plugins"
