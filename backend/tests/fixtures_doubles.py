"""The network and plugin doubles the app tests stand in with."""

from __future__ import annotations

import os
from pathlib import Path

import pytest

from app.plugins.host import LoadedPlugin, PluginHost
from tests.feeds import REPO_ROOT, FakeWeb


@pytest.fixture(autouse=True)
def _isolate_matte_env(monkeypatch: pytest.MonkeyPatch, tmp_path: Path) -> None:
    """Keep the machine's matte models and ambient `MATTE_*` knobs out of every test."""
    for name in list(os.environ):
        if name.startswith("MATTE_"):
            monkeypatch.delenv(name, raising=False)
    monkeypatch.setenv("MATTE_MODEL_DIR", str(tmp_path / "no-matte-models"))
    from app.core import matte

    monkeypatch.setattr(
        matte, "TOOLS", Path(matte.__file__).resolve().parent / "models" / "tools.json"
    )
    matte.tools.cache_clear()


@pytest.fixture()
def web() -> FakeWeb:
    return FakeWeb()


@pytest.fixture(scope="module")
def plugins() -> dict[str, LoadedPlugin]:
    loaded, _ = PluginHost(REPO_ROOT / "plugins").discover()
    return {p.manifest.id: p for p in loaded}
