"""Health helpers kept apart from the FastAPI entry point's route wiring."""

from __future__ import annotations

from pathlib import Path


def script_heads(root: Path) -> list[str]:
    """The Alembic heads this checkout declares."""
    from alembic.script import ScriptDirectory

    from app.migrations import alembic_config

    return ScriptDirectory.from_config(alembic_config(root)).get_heads()
