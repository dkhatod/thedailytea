"""Shard runner contract: exact selection (no marker narrowing), xdist width and manifest."""

from __future__ import annotations

import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "scripts"))

import verify_shard  # noqa: E402  # pyrefly: ignore[missing-import]
from tools.test_visibility import shard_support  # noqa: E402  # pyrefly: ignore[missing-import]


def test_shard_command_keeps_slow_tests_and_accepts_jobs() -> None:
    command = verify_shard.shard_command(["backend/tests/test_slow.py"], jobs=4)
    assert "not slow" not in command and command.count("-m") == 1, command
    assert command[1:5] == ["-m", "pytest", "-q", "-p"], command
    assert "no:randomly" in command
    assert command[command.index("-n") + 1] == "4"
    assert command[command.index("--dist") + 1] == "loadfile"
    assert command[-1] == "backend/tests/test_slow.py"


def test_manifest_records_run_wall_and_observed_counts(tmp_path: Path) -> None:
    home = tmp_path / "runs"
    run_dir = home / "20261228T000000-abcdef0123"
    run_dir.mkdir(parents=True)
    (run_dir / "summary.json").write_text(
        json.dumps({"verdict": "green", "counts": {"passed": 3, "failed": 0, "skipped": 0}}),
        encoding="utf-8",
    )
    out = tmp_path / "shard-2.json"
    shard_support.write_manifest(
        out,
        files=["backend/tests/test_a.py"],
        index="2",
        run=run_dir.name,
        wall_s=12.3456,
        rc=0,
        killed=False,
        home=home,
    )
    manifest = json.loads(out.read_text(encoding="utf-8"))
    assert manifest["index"] == 2 and manifest["run"] == run_dir.name
    assert manifest["wall_s"] == 12.346 and manifest["verdict"] == "green"
    assert manifest["counts"]["passed"] == 3 and manifest["files"] == ["backend/tests/test_a.py"]
