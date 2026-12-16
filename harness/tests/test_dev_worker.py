"""The local worker leaves telemetry to Settings' default (on, `<repo>/harness-local/performance`).

The Makefile no longer injects a directory: one owner for the default is
`Settings.telemetry_dir`, which `make config --key telemetry_dir` explains.
An operator's `TDT_TELEMETRY_DIR` still passes through the recipe environment
untouched.
"""

import os
import subprocess
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[2]


@pytest.mark.parametrize(
    ("name", "override"),
    [
        ("TDT_TELEMETRY_DIR", None),
        ("TDT_TELEMETRY_DIR", "/var/lib/custom-telemetry"),
        ("TDT_TELEMETRY_DIR", ""),
    ],
)
def test_dev_worker_does_not_force_a_telemetry_directory(
    tmp_path: Path, name: str, override: str | None
) -> None:
    uv = tmp_path / "uv"
    uv.write_text('#!/bin/sh\nprintf "%s\\n%s\\n" "$RUN_WORKER" "$TDT_TELEMETRY_DIR"\n')
    uv.chmod(0o755)
    env = dict(os.environ, PATH=f"{tmp_path}{os.pathsep}{os.environ['PATH']}")
    env.pop("TDT_TELEMETRY_DIR", None)
    if override is not None:
        env[name] = override
    result = subprocess.run(
        ["make", "--silent", "--no-print-directory", "dev-worker"],
        cwd=ROOT,
        env=env,
        text=True,
        check=True,
        capture_output=True,
    )
    expected = override if override is not None else ""
    assert result.stdout.splitlines()[:2] == ["1", expected]
