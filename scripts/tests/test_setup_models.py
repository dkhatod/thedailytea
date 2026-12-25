"""`make setup` and the bootstrap fetch and verify the ignored core weights."""

from __future__ import annotations

from pathlib import Path

BOOTSTRAP = Path(__file__).resolve().parents[1] / "setup.sh"


def test_setup_runs_the_verified_model_fetch_before_setup() -> None:
    lines = [
        line.strip()
        for line in BOOTSTRAP.read_text().splitlines()
        if line.strip() and not line.strip().startswith("#")
    ]
    fetch = next(i for i, line in enumerate(lines) if "scripts/fetch_core_models.py" in line)
    setup_py = max(i for i, line in enumerate(lines) if '"$ROOT/scripts/setup.py"' in line)
    assert fetch < setup_py, lines
