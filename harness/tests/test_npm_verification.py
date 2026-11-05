"""Run npm's real scripts with stubbed Vitest and Playwright binaries."""

import os
import shutil
import subprocess
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[2]


@pytest.mark.parametrize("fail", ["", "vitest", "playwright"])
def test_npm_test_runs_suites_once_and_propagates_failure(tmp_path: Path, fail: str) -> None:
    shutil.copy(ROOT / "frontend/package.json", tmp_path / "package.json")
    binaries = tmp_path / "node_modules/.bin"
    binaries.mkdir(parents=True)
    for name in ("vitest", "playwright"):
        binary = binaries / name
        binary.write_text(f'#!/bin/sh\necho "{name} $*" >> "$CALLS"\n[ "{name}" != "$FAIL" ]\n')
        binary.chmod(0o755)
    log = tmp_path / "calls"
    result = subprocess.run(
        ["npm", "run", "test"],
        cwd=tmp_path,
        capture_output=True,
        text=True,
        env=os.environ | {"CALLS": str(log), "FAIL": fail},
    )
    calls = log.read_text().splitlines()
    assert calls[0] == "vitest --run"
    assert calls[1:] == ([] if fail == "vitest" else ["playwright test"])
    assert (result.returncode == 0) == (not fail)
