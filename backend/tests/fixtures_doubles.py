"""The network and plugin doubles the app tests stand in with."""

from __future__ import annotations

import pytest

from app.plugins.host import LoadedPlugin, PluginHost
from tests.feeds import REPO_ROOT, FakeWeb


@pytest.fixture()
def web() -> FakeWeb:
    return FakeWeb()


@pytest.fixture(scope="module")
def plugins() -> dict[str, LoadedPlugin]:
    loaded, _ = PluginHost(REPO_ROOT / "plugins").discover()
    return {p.manifest.id: p for p in loaded}
