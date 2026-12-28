"""The script import sweep probes children concurrently and keeps every child's verdict."""

from __future__ import annotations

import sys
import threading
import time
from pathlib import Path

import pytest

SCRIPTS = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(SCRIPTS / "tests"))

import test_script_cli_imports as cli  # noqa: E402  # pyrefly: ignore[missing-import]


def test_the_sweep_probes_scripts_concurrently(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    scripts = [tmp_path / f"zz_{index}.py" for index in range(6)]
    monkeypatch.setattr(cli, "_scripts", lambda: scripts)
    monkeypatch.setattr(cli, "EXPECTED", len(scripts))
    lock = threading.Lock()
    active = 0
    peak = 0
    seen: list[str] = []

    def probe(script: Path, env: dict[str, str]) -> str | None:
        nonlocal active, peak
        with lock:
            active += 1
            peak = max(peak, active)
            seen.append(script.name)
        time.sleep(0.05)
        with lock:
            active -= 1
        return "zz_2.py: boom" if script.name == "zz_2.py" else None

    monkeypatch.setattr(cli, "_probe", probe)
    with pytest.raises(AssertionError, match=r"zz_2\.py: boom"):
        cli.test_every_scripts_module_imports_in_a_child_with_no_pythonpath()
    assert peak >= 2, f"probes overlapped only {peak}-deep; the sweep still runs serially"
    assert sorted(seen) == sorted(script.name for script in scripts)
