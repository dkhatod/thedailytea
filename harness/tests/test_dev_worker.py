"""The local worker launches with a private telemetry destination by default."""

import os
import subprocess
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[2]


@pytest.mark.parametrize("override", [None, "/var/lib/custom-telemetry", ""])
def test_dev_worker_sets_telemetry_directory(tmp_path: Path, override: str | None) -> None:
    uv = tmp_path / "uv"
    uv.write_text('#!/bin/sh\nprintf "%s\\n%s\\n%s\\n" "$RUN_WORKER" "$TDT_PERFORMANCE_DIR" "$*"\n')
    uv.chmod(0o755)
    env = dict(os.environ, PATH=f"{tmp_path}{os.pathsep}{os.environ['PATH']}")
    env.pop("TDT_PERFORMANCE_DIR", None)
    if override is not None:
        env["TDT_PERFORMANCE_DIR"] = override
    result = subprocess.run(
        ["make", "--silent", "--no-print-directory", "dev-worker"],
        cwd=ROOT,
        env=env,
        text=True,
        check=True,
        capture_output=True,
    )
    assert result.stdout.splitlines() == [
        "1",
        override if override is not None else str(ROOT / "harness-local/performance"),
        "run python -m app.worker",
    ]
