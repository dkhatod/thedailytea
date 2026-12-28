"""The row-block fixture composes through the shared pack cache."""

from __future__ import annotations

import sys
from pathlib import Path
from types import SimpleNamespace

import pytest

SCRIPTS = Path(__file__).resolve().parents[1]
REPO = SCRIPTS.parent
for _path in (str(SCRIPTS), str(REPO), str(REPO / "backend")):
    if _path not in sys.path:
        sys.path.insert(0, _path)

from scripts.tests import test_pack_row_blocks as rows  # noqa: E402

from app.curated.probes import pack_cache  # noqa: E402  # pyrefly: ignore[missing-import]


def test_the_row_block_fixture_composes_through_the_shared_pack_cache(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    pack_cache.clear()
    calls: list[int] = []
    keys: list[str] = []

    def fake_compose(**kwargs):
        calls.append(1)
        keys.append(pack_cache.compose_key(**kwargs))
        return SimpleNamespace()

    monkeypatch.setattr(pack_cache, "compose_plans", fake_compose)
    monkeypatch.setattr(rows, "stored_plans", lambda plans: plans)
    try:
        rows._composed(rows.pack_style(rows.INDEX_PACK))
        rows._composed(rows.pack_style(rows.INDEX_PACK))
        assert calls == [1]
        assert keys and keys[0]
    finally:
        pack_cache.clear()
