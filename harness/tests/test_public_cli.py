"""A clean checkout needs neither contributor identity nor historical state."""

import shutil
import subprocess
import sys
from pathlib import Path


def test_cold_checkout(tmp_path: Path) -> None:
    source = Path(__file__).resolve().parents[1]
    harness = tmp_path / "harness"
    shutil.copytree(source / "bin", harness / "bin", ignore=shutil.ignore_patterns("__pycache__"))
    shutil.copy(source / "harness.toml", harness)
    (tmp_path / "pyproject.toml").write_text("[tool.tdt.seam_checks]\n")

    def run(*args: str) -> subprocess.CompletedProcess[str]:
        return subprocess.run(
            [sys.executable, "harness/bin/harness.py", *args],
            cwd=tmp_path,
            text=True,
            capture_output=True,
        )

    help_text = run("--help")
    assert help_text.returncode == 0, help_text.stderr
    assert "friction" in help_text.stdout
    for command in ("task", "recall", "digest", "capture", "promote", "use", "resolve", "rules"):
        result = run(command, "--help")
        assert result.returncode == 2, command
    assert run("corpus", "list").returncode == 0
    assert not (tmp_path / "harness-local").exists()
    assert not (harness / "tasks").exists()
