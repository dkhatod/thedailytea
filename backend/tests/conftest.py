"""Shared test configuration.

**Isolate tests from the developer's `.env`.** `Settings` has
`env_file=".env"` (§10), so without this every test picks up whatever local
configuration happens to exist. A developer's real `DATABASE_URL` then changes
test outcomes, which makes failures unreproducible in CI.

Tests that need a real database are marked `slow` and excluded from
`verify-fast` (§13).
"""

from __future__ import annotations

import os
from collections.abc import Iterator
from pathlib import Path

import pytest


@pytest.fixture(autouse=True)
def _isolate_from_local_env(monkeypatch: pytest.MonkeyPatch, tmp_path: Path) -> Iterator[None]:
    """Stop `.env` and ambient TDT_/DATABASE_* variables from reaching tests.

    `chdir` into a temporary directory means pydantic-settings finds no `.env`
    at the working directory, so each test states its own configuration
    explicitly instead of inheriting one.
    """
    for name in list(os.environ):
        if name.startswith(("TDT_", "DATABASE_")) or name in {
            "SECRETS_KEY",
            "SIGNUP_MODE",
            "PLUGINS_DIR",
            "MODELS_DIR",
            "ENVIRONMENT",
            "TIMEZONE",
        }:
            monkeypatch.delenv(name, raising=False)

    monkeypatch.chdir(tmp_path)
    yield
