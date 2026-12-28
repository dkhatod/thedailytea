"""verify_changed --static-only runs only the static stage for the checks floor."""

from __future__ import annotations

import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "scripts"))

from scripts import verify_changed  # noqa: E402


def test_static_only_runs_verify_static_changed_and_no_suite() -> None:
    calls: list[tuple[str, ...]] = []

    def fake(argv, **_kwargs) -> subprocess.CompletedProcess[str]:
        calls.append(tuple(str(a) for a in argv))
        return subprocess.CompletedProcess([str(a) for a in argv], 0, "", "")

    code = verify_changed.main(["--base", "HEAD", "--static-only"], run=fake)
    assert code == 0
    assert len(calls) == 1, calls
    assert calls[0][:2] == ("make", "verify-static-changed"), calls[0]
    assert "BASE=HEAD" in " ".join(calls[0]), calls[0]
