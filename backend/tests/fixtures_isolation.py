"""A test's own environment instead of the machine's.

All three fixtures remove a dependency on whatever else is set up around the
run: a developer's `.env` and ambient `TDT_`/`DATABASE_*` variables, a live
worker, and the edition ceiling's current default. Split out of `conftest.py`
by subject: `conftest.py` imports these names, so the autouse fixtures keep
firing and pytest still discovers them without any test changing.
"""

from __future__ import annotations

import os
from collections.abc import Iterator
from pathlib import Path

import pytest


@pytest.fixture(autouse=True)
def _no_live_worker(monkeypatch: pytest.MonkeyPatch) -> None:
    """Tests have no worker, so adding a source must not wait to check it.

    The check is opted into in `test_source_check_db.py`, which runs the worker.
    """

    async def _dead(_: object) -> bool:
        return False

    monkeypatch.setattr("app.services.sources.worker_is_alive", _dead)


@pytest.fixture(autouse=True)
def _isolate_from_local_env(monkeypatch: pytest.MonkeyPatch, tmp_path: Path) -> Iterator[None]:
    """Stop `.env` and ambient TDT_/DATABASE_* variables from reaching tests.

    `chdir` into a temporary directory means pydantic-settings finds no `.env`
    at the working directory, so each test states its own configuration
    explicitly instead of inheriting one.
    """
    # Corpus-location parameters are explicit test configuration (like
    # TEST_DATABASE_URL): a lane pointing them at an empty directory must see
    # the absence it asked for, including in subprocess probes the tests spawn.
    keep = {"TDT_CORPUS_DIR", "TDT_REFETCHED_CORPUS", "TDT_MEASURED_CORPUS"}
    for name in list(os.environ):
        if name in keep:
            continue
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


@pytest.fixture()
def page_ceiling(monkeypatch: pytest.MonkeyPatch):
    """Set the edition page ceiling for one test, whatever its default.

    Ceiling-overflow tests should state a tiny ceiling (2) and small inputs
    instead of constructing hundreds of items sized to today's default —
    the parameter's default has moved before (24 -> 100) and broken every test
    that hardcoded material counts against it.

    Patching the resolver in each consumer namespace (not the env) is
    deliberate: `load_settings()` needs DATABASE_URL/SECRETS_KEY, which
    unit tests legitimately lack. A new consumer of
    `page_bounds.edition_pages_max` must be added to this list.
    """
    import app.api.v1.editions as editions_api
    import app.composition.page_check as page_check
    import app.composition.sheet as sheet
    import app.services.layouts as layouts

    def set_ceiling(pages: int) -> None:
        for module in (sheet, page_check, layouts, editions_api):
            monkeypatch.setattr(module, "edition_pages_max", lambda: pages, raising=False)

    return set_ceiling
