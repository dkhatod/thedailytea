"""D3's live resolver probe states its settings env instead of inheriting conflicting URLs."""

from __future__ import annotations

import pytest
from scripts import run_drills
from scripts.run_drills import RESULTS


def test_d3_live_probe_ignores_an_ambient_conflicting_direct_database_url(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.setenv(
        "DATABASE_DIRECT_URL",
        "postgresql+psycopg://dailytea:dailytea@localhost:5432/dailytea",
    )
    RESULTS.clear()
    try:
        run_drills.d3(use_memguard=False)
        record = RESULTS[-1]
        live = next(k for k in record["assertions"] if k.startswith("resolver probe"))
        assert record["assertions"][live] is True, record
        assert record["verdict"] == "PASS_WITH_FINDING", record
    finally:
        RESULTS.clear()
