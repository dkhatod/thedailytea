"""The census dates each script by its own `.py` commit, not a derived JSON sharing its stem."""

from __future__ import annotations

import sys
from pathlib import Path
from types import SimpleNamespace

import pytest

SCRIPTS = Path(__file__).resolve().parents[1]
if str(SCRIPTS) not in sys.path:
    sys.path.insert(0, str(SCRIPTS))

import scripts_inventory as inv  # noqa: E402  # pyrefly: ignore[missing-import]


def test_last_change_reads_the_script_not_a_newer_derived_json_with_its_stem(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """`scripts_inventory.json` shares the `scripts_inventory` stem: committing the census used
    to date the script today, so one re-derive was stale as soon as its own commit landed."""
    log = (
        "@2026-12-19\nscripts/scripts_inventory.json\nscripts/one.json\n"
        "@2026-12-01\nscripts/one.py\n"
    )
    monkeypatch.setattr(inv.proc, "run", lambda *_a, **_k: SimpleNamespace(code=0, stdout=log))
    assert inv._last_change(tmp_path) == {"one": "2026-12-01"}
